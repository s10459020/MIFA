"""Regression checks for the declared record and admission contracts."""
import json
import unittest
from validate_l1 import CURRENT
from merge_json_text import merge_json_text
from test_workflow_gates import reachable


class RecordFlowGuards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        plan = json.loads((CURRENT / "modules/plan.json").read_text())
        cls.ops = {o["id"]: o for o in plan["function"]["operations"]}

    def test_planning_approval_and_unknown(self):
        flow = self.ops["F023"]["flow"]
        nodes = {n["id"]: n for n in flow["steps"]}
        self.assertEqual(nodes["N032"]["branches"]["pending"], "N013")
        self.assertEqual(nodes["N033"]["branches"]["unknown"], "N014")
        self.assertEqual(nodes["N030"]["branches"]["keep"], "N009")
        self.assertTrue(reachable(flow, "N032", "N010"))
        self.assertFalse(reachable(flow, "N032", "N010", ("N033",)))

    def test_pause_and_completion_gates(self):
        flow = self.ops["F024"]["flow"]
        nodes = {n["id"]: n for n in flow["steps"]}
        self.assertEqual(nodes["N034"]["branches"]["paused"], "N025")
        self.assertEqual(nodes["N034"]["branches"]["unknown"], "N026")
        self.assertFalse(reachable(flow, "N015", "N023", ("N034",)))
        self.assertFalse(reachable(flow, "N015", "N023", ("N022",)))

    def test_history_and_conflicting_fields(self):
        old = '{"sections":[{"id":"S001","result":"a"}],"reason":"original"}'
        incoming = '{"sections":[{"id":"S001","result":"a"},{"id":"S002","result":"b"}]}'
        merged = json.loads(merge_json_text(old, incoming))
        self.assertEqual([s["id"] for s in merged["sections"]], ["S001", "S002"])
        self.assertEqual(merged["reason"], "original")
        for conflict in ('{"sections":[{"id":"S001","result":"changed"}]}',
                         '{"reason":"changed"}'):
            with self.assertRaises(ValueError):
                merge_json_text(old, conflict)


if __name__ == "__main__":
    unittest.main()
