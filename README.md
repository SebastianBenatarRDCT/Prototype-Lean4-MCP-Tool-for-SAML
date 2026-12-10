# Lean Compliance MCP prototype

A local stdio MCP server using the official MCP Python SDK v1 API.
Requires Python 3.10+ and a Lean 4 installation on PATH. No Mathlib required.
This is a prototype, not an audited compliance product.

## Setup
1. Install Lean 4 using its official installation instructions. Ensure `lean --version` works.
2. Create a Python virtual environment; install `pip install -r requirements.txt`.
3. Run `python -m unittest -v` and `python check_example.py`.
4. Configure your MCP client using the template below, replacing both absolute paths.
5. Use `python server.py` only as a stdio MCP process, not an interactive CLI.

```json
{"mcpServers":{"lean-compliance":{"command":"/absolute/path/to/venv/bin/python","args":["/absolute/path/to/project/server.py"]}}}
```

LEAN_BIN optionally selects a trusted Lean executable. Pin the deployed Lean version
and Python dependencies after validating in your environment.

## Tool
`check_compliance(facts, rules)` accepts the two fields in example.json.
`export_check_compliance_call(facts, rules)` writes `check-compliance.json` and
exposes it as the `export://check-compliance.json` resource. Download that JSON
from the MCP client and run it locally with:

```bash
python run_export.py check-compliance.json
```

Rules express conditions that should HOLD, not failure conditions.
Operators: {"fact":"identifier"}, {"not": expr}, {"all":[expr,...]},
{"any":[expr,...]}, {"implies":[antecedent,consequent]}.
All/any take 1..20 operands. Values must be Boolean or null. Missing/null is
unknown, never silently false. Any missing referenced fact makes that entire
rule unknown (conservative, even when short-circuit logic could decide it).
Identifiers use ASCII letters, digits, dots, underscores, hyphens, starting
with a letter. Each rule has exactly id and assert; IDs must be unique.
Each expression is additionally limited to 500 AST nodes, and a request to
1,000 nodes in total. This keeps generated Lean propositions within a
predictable elaboration budget; the JSON byte limit alone does not prevent
large, deeply nested connective trees.

## Execution and guarantees
For known rules the trusted renderer generates closed Lean propositions from
Boolean literals. Lean evaluates each proposition, then a SECOND Lean invocation
checks a theorem of the proposition (pass) or its negation (fail), using `by decide`.
No `sorry`, user Lean source, external axioms, or `native_decide` are generated.
Only after the second invocation succeeds are verdicts returned.
An unknown rule gets no theorem. Overall status is fail if any proven failure
exists, otherwise unknown if evidence is missing, otherwise pass. Execution
failure returns error, never a pass. proof_checked means known-rule certificates
were checked, NOT that unknown rules passed. Certificates and SHA-256 hashes are
returned; the hash is identification, not a signature or independently trusted attestation.

Operational failures (including a missing Lean executable, rejection, or timeout)
are returned as an MCP tool error (`isError: true`), not as a normal compliance
result. A client or model must not state a compliance verdict after a tool error;
it should report the error or retry with a smaller request.

The certificate proves literal instances, not correctness of the Python parser,
the renderer, every possible rule, metadata authenticity, or a live login.
Original field names and policy provenance are not embedded in the certificate;
retain the exact input and output together for review. The truth of supplied
facts and adequacy of selected policies remain external assumptions.

## Safety and deployment
The API deliberately accepts no arbitrary Lean. Payload size, expression depth,
rule count, and per-invocation timeout are bounded. Source files are temporary;
Lean runs single-threaded without a shell. This is NOT an OS sandbox: use a
non-root container with memory/CPU limits, restricted filesystem access and no
network for production. Keep this stdio-only prototype local; it has no network
authentication, tenancy, persistent audit storage, live identity-system adapters,
or legal/regulatory rule packs. Do not use LLM-invented facts as compliance evidence.

## Verification status
Python syntax and dependency-free unit tests were checked during generation.
Lean and MCP end-to-end integration were not run in the generation environment.
The integration test will skip if Lean is absent. Validate and pin a Lean version
before relying on the prototype. Example expected statuses: fail, pass, unknown;
overall fail, provided Lean executes successfully.
