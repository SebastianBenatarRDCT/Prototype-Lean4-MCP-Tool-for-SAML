import shutil
import unittest
from engine import prepare, check_compliance

class Tests(unittest.TestCase):
    def test_unknown(self):
        r = check_compliance({}, [{"id":"a", "assert":{"fact":"missing"}}])
        self.assertEqual(r["status"], "unknown")
        self.assertFalse(r["proof_checked"])
    def test_invalid_fact(self):
        with self.assertRaises(ValueError):
            prepare({"x":1}, [{"id":"a", "assert":{"fact":"x"}}])
    def test_no_code(self):
        with self.assertRaises(ValueError):
            prepare({}, [{"id":"a", "assert":{"fact":"x\n#eval bad"}}])
    def test_compile(self):
        p = prepare({"a":True,"b":False}, [{"id":"r", "assert":{"implies":[{"fact":"a"},{"fact":"b"}]}}])
        self.assertEqual(p[0][1], "(True → False)")
    def test_expression_node_limit(self):
        expr = {"fact": "a"}
        for _ in range(3):
            expr = {"all": [expr] * 10}
        with self.assertRaisesRegex(ValueError, "at most 500 nodes"):
            prepare({"a": True}, [{"id": "too-large", "assert": expr}])
    def test_total_expression_node_limit(self):
        rules = [{"id": f"r{i}", "assert": {"all": [{"fact": "a"}] * 20}}
                 for i in range(48)]
        with self.assertRaisesRegex(ValueError, "request may contain at most 1000"):
            prepare({"a": True}, rules)
    @unittest.skipUnless(shutil.which("lean"), "Lean not installed")
    def test_lean(self):
        r = check_compliance({"a":True,"b":False}, [
            {"id":"pass", "assert":{"fact":"a"}},
            {"id":"fail", "assert":{"fact":"b"}}])
        self.assertEqual(r["status"], "fail")
        self.assertTrue(r["proof_checked"])
        self.assertEqual([x["status"] for x in r["results"]], ["pass","fail"])

if __name__ == "__main__":
    unittest.main()
