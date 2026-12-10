import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,79}$")
MAX_RULES = 50
MAX_EXPR_NODES = 500
MAX_TOTAL_EXPR_NODES = 1_000

def compile_expr(expr, facts, depth=0, budget=None, total_budget=None):
    if budget is None:
        budget = [MAX_EXPR_NODES]
    budget[0] -= 1
    if budget[0] < 0:
        raise ValueError(f"Expressions may contain at most {MAX_EXPR_NODES} nodes")
    if total_budget is not None:
        total_budget[0] -= 1
        if total_budget[0] < 0:
            raise ValueError(f"A request may contain at most {MAX_TOTAL_EXPR_NODES} expression nodes")
    if depth > 12 or not isinstance(expr, dict) or len(expr) != 1:
        raise ValueError("Expressions must have one operator; maximum depth is 12")
    op, value = next(iter(expr.items()))
    if op == "fact":
        if not isinstance(value, str) or not NAME.fullmatch(value):
            raise ValueError("Invalid fact identifier")
        v = facts.get(value)
        return ("True" if v else "False", set()) if v is not None else ("True", {value})
    if op == "not":
        p, missing = compile_expr(value, facts, depth + 1, budget, total_budget)
        return f"(Not ({p}))", missing
    if op not in ("all", "any", "implies") or not isinstance(value, list):
        raise ValueError("Supported operators: fact, not, all, any, implies")
    if not 1 <= len(value) <= 20 or (op == "implies" and len(value) != 2):
        raise ValueError("Invalid operator arity (1..20 children; implies needs 2)")
    parts = [compile_expr(x, facts, depth + 1, budget, total_budget) for x in value]
    sep = {"all": " ∧ ", "any": " ∨ ", "implies": " → "}[op]
    return "(" + sep.join(p for p, _ in parts) + ")", set().union(*(m for _, m in parts))

def prepare(facts, rules):
    if not isinstance(facts, dict) or len(facts) > 500:
        raise ValueError("Provide at most 500 facts")
    for k, v in facts.items():
        if not isinstance(k, str) or not NAME.fullmatch(k) or (v is not None and type(v) is not bool):
            raise ValueError("Facts must map identifiers to true, false, or null")
    if not isinstance(rules, list) or not 1 <= len(rules) <= MAX_RULES:
        raise ValueError("Provide 1..50 rules")
    if len(__import__('json').dumps(rules)) > 64000:
        raise ValueError("Rules payload too large")
    result, seen = [], set()
    total_budget = [MAX_TOTAL_EXPR_NODES]
    for rule in rules:
        if not isinstance(rule, dict) or set(rule) != {"id", "assert"}:
            raise ValueError("Each rule needs exactly id and assert")
        name = rule['id']
        if not isinstance(name, str) or not NAME.fullmatch(name) or name in seen:
            raise ValueError("Invalid or duplicate rule id")
        seen.add(name)
        prop, missing = compile_expr(rule['assert'], facts, total_budget=total_budget)
        result.append((name, prop, missing))
    return result

def invoke(lean, path):
    try:
        p = subprocess.run([lean, '-j', '1', str(path)], capture_output=True,
                           text=True, timeout=120, cwd=path.parent)
    except subprocess.TimeoutExpired as e:
        raise RuntimeError("Lean timed out; no compliance verdict issued") from e
    if p.returncode:
        raise RuntimeError("Lean rejected the generated module: " + (p.stdout + p.stderr)[-3000:])
    return p.stdout

def check_compliance(facts, rules):
    prepared = prepare(facts, rules)
    known = [(i, name, prop) for i, (name, prop, missing) in enumerate(prepared) if not missing]
    rows = [{"id": name, "status": "unknown", "missing_facts": sorted(missing)}
            for name, _, missing in prepared]
    if not known:
        return {"status": "unknown", "results": rows, "proof_checked": False}
    lean = shutil.which(os.environ.get('LEAN_BIN', 'lean'))
    if not lean:
        return {"status": "error", "error": "Lean executable not found", "proof_checked": False}
    try:
        with tempfile.TemporaryDirectory(prefix='lean-compliance-') as tmp:
            path = Path(tmp) / 'Check.lean'
            evaluation = 'import Lean\n' + '\n'.join(
                f'#eval IO.println ("RULE_{i}=" ++ toString (decide ({prop})))' for i, _, prop in known)
            path.write_text(evaluation, encoding='utf-8')
            output = invoke(lean, path)
            values = dict(re.findall(r'^RULE_(\d+)=(true|false)$', output, re.MULTILINE))
            certificate = 'import Lean\n\n'
            for i, name, prop in known:
                if str(i) not in values:
                    raise RuntimeError('Missing Lean evaluation result')
                passed = values[str(i)] == 'true'
                claim = prop if passed else f'Not ({prop})'
                certificate += f'theorem rule_{i} : {claim} := by decide\n\n'
                rows[i] = {'id': name, 'status': 'pass' if passed else 'fail',
                           'theorem': f'rule_{i}', 'missing_facts': []}
            path.write_text(certificate, encoding='utf-8')
            invoke(lean, path)
            version = subprocess.run([lean, '--version'], capture_output=True, text=True, timeout=5)
            status = 'fail' if any(r['status'] == 'fail' for r in rows) else (
                'unknown' if any(r['status'] == 'unknown' for r in rows) else 'pass')
            return {'status': status, 'results': rows, 'proof_checked': True,
                    'lean_version': version.stdout.strip(), 'certificate': certificate,
                    'certificate_sha256': hashlib.sha256(certificate.encode()).hexdigest(),
                    'scope': 'Supplied Boolean facts and rules only; unknown rules have no theorem.'}
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
        return {'status': 'error', 'error': str(e), 'proof_checked': False}
