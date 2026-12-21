import json
import unittest
from merge_json_text import merge_json_text
from validate_l1 import CURRENT


class RecordPreservation(unittest.TestCase):
    def test_merge(self):
        self.assertEqual(merge_json_text("legacy text", None), "legacy text")
        old = '{"sections":[{"id":"S001","result":"a"}]}'
        self.assertEqual(json.loads(merge_json_text(old, None)), json.loads(old))
        new = '{"sections":[{"id":"S001","result":"a"},{"id":"S002","result":"b"}],"reason":"stop"}'
        merged = json.loads(merge_json_text(old, new))
        self.assertEqual(len(merged["sections"]), 2)
        self.assertEqual(merged["reason"], "stop")
        with self.assertRaises(ValueError):
            merge_json_text(old, '{"sections":[{"id":"S001","result":"b"}]}')
        with self.assertRaises(ValueError):
            merge_json_text("legacy text", new)

    def test_function_contracts(self):
        plan = json.loads((CURRENT / "modules/plan.json").read_text())
        ops = {o["id"]: o for o in plan["function"]["operations"]}
        for fid in ("F020", "F021"):
            self.assertIn("merge", ops[fid]["effects"][1]["set"][1])
        self.assertEqual(ops["F022"]["effects"], [{"delete": "$t"}])
        rule = next(c for c in plan["constraint"]["rules"] if c["id"] == "C018")
        clauses = rule["require"]["and"]
        self.assertIn({"eq": ["$input.confirmed", True]}, clauses)
        self.assertIn({"eq": [{"incoming_count": {"relation": "R001", "to": "$t"}}, 0]}, clauses)
        self.assertIn({"eq": [{"size": "D001"}, 1]}, clauses)

    def test_clear_guard_cases(self):
        plan = json.loads((CURRENT / "modules/plan.json").read_text())
        rule = next(c["require"] for c in plan["constraint"]["rules"] if c["id"] == "C018")
        def allowed(project, count, task, incoming, confirmed):
            env = {"p": project, "t": task, "input": {"confirmed": confirmed}}
            def evaluate(v):
                if isinstance(v, str) and v.startswith("$"):
                    parts = v[1:].split(".")
                    result = env[parts[0]]
                    for part in parts[1:]: result = result[part]
                    return result
                if not isinstance(v, dict): return v
                name, arg = next(iter(v.items()))
                if name == "and": return all(evaluate(x) for x in arg)
                if name == "eq": return evaluate(arg[0]) == evaluate(arg[1])
                if name == "size": return count
                if name == "incoming_count": return incoming
                raise AssertionError(name)
            return evaluate(rule)
        task = {"state": "PENDING", "note": None}
        self.assertTrue(allowed({"state": "CLOSED"}, 1, task, 0, True))
        self.assertFalse(allowed({"state": "ACTIVE"}, 1, task, 0, True))
        self.assertFalse(allowed({"state": "CLOSED"}, 2, task, 0, True))
        self.assertFalse(allowed({"state": "CLOSED"}, 1, task, 1, True))
        self.assertFalse(allowed({"state": "CLOSED"}, 1, task, 0, False))
        self.assertFalse(allowed({"state": "CLOSED"}, 1, dict(task, state="DONE"), 0, True))
        self.assertFalse(allowed({"state": "CLOSED"}, 1, dict(task, note="history"), 0, True))
