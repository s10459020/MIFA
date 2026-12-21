from l1_source import load_projection, collapse_projection
"""Regression tests for structured control rules and L2 reference checks."""
import copy
import json
import unittest
from validate_l1 import CURRENT, BASELINE, validate_document
from validate_links import validate_links


class ControlRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.l1 = load_projection(CURRENT)
        cls.schema = json.loads(BASELINE.read_text())
        cls.modules = [json.loads((CURRENT / f).read_text()) for f in cls.l1["modules"]]

    def test_current_links(self):
        self.assertEqual(validate_links(self.l1, self.modules), [])

    def test_control_contracts(self):
        p = self.l1
        self.assertEqual(p["execution"]["order"], [
            "validate_input", "check_admission", "stage_effects", "validate_state", "commit"])
        self.assertEqual(p["execution"]["failure"], "discard_operation")
        self.assertNotIn("mode_rules", p)
        self.assertEqual(p["input_control"]["resume"]["unknown_effect"], "verify_first")
        self.assertEqual(p["input_control"]["scope"]["explicit_function"], "respect_active_node")
        self.assertEqual(p["definition_rules"]["identifier"]["allocation"]["delete"], "retain_high_water")
        self.assertEqual(p["input_control"]["guidance"]["recommendation"], "no_implicit_approval")

    def test_target_completion_uses_basic_rules(self):
        outcome = next(m for m in self.modules if m["module"] == "Outcome")
        rules = {r["id"]: r for r in outcome["constraint"]["rules"]}
        self.assertEqual(rules["C021"]["operation"], "F029")
        self.assertEqual(rules["C021"]["require"], {"eq": ["$t.state", "OPEN"]})
        self.assertNotIn("C023", rules)
        self.assertNotIn("C024", rules)
        self.assertTrue(all("modes" not in m for m in self.modules))

    def test_invalid_control_declarations(self):
        changes = [
            lambda p: p["inheritance"]["parent"].pop("cycle"),
            lambda p: p["execution"].update(order="commit"),
            lambda p: p.update(mode_rules={}),
            lambda p: p["definition_rules"]["identifier"]["format"].update(digits="three"),
            lambda p: p["input_control"]["scope"].update(unknown_field="allow"),
            lambda p: p["input_control"]["resume"].pop("unknown_effect"),
            lambda p: p["query"].update(mutation={}),
        ]
        for change in changes:
            with self.subTest(change=change):
                p = copy.deepcopy(self.l1)
                change(p)
                self.assertTrue(validate_document(collapse_projection(p), self.schema))

    def test_schema_does_not_fix_policy_values(self):
        p = copy.deepcopy(self.l1)
        p["execution"]["flow_commit"] = "alternative_policy"
        self.assertEqual(validate_document(collapse_projection(p), self.schema), [])

    def test_unknown_l1_references(self):
        for mutate in (
            lambda p: p["expressions"]["eq"]["inputs"].update(left="Unknown"),
            lambda p: p["expressions"]["eq"].update(form="value"),
        ):
            p = copy.deepcopy(self.l1)
            mutate(p)
            self.assertEqual(validate_document(collapse_projection(p), self.schema), [])
            self.assertTrue(validate_links(p, self.modules))

    def test_invalid_links(self):
        def module(ms, name):
            return next(m for m in ms if m["module"] == name)
        changes = [
            lambda ms: module(ms, "Project").update(parents=["Outcome"]),
            lambda ms: module(ms, "Plan").update(parents=["Missing"]),
            lambda ms: module(ms, "Feedback").update(parents=["Project"]),
            lambda ms: module(ms, "Plan").update(parents=["Feedback"]),
            lambda ms: module(ms, "Plan").update(parents=["Project", "Feedback", "Feedback"]),
            lambda ms: module(ms, "Plan").update(modes={"Standard": {"D004": False}}),
            lambda ms: module(ms, "Outcome").update(modes={}),
            lambda ms: module(ms, "Plan")["definition"]["relations"][0].update(to="D999"),
            lambda ms: module(ms, "Plan")["function"]["entry"][0]["cases"].update(PENDING=["F999"]),
            lambda ms: next(o for o in module(ms, "Plan")["function"]["operations"]
                            if o["id"] == "F024")["flow"]["steps"][0].update(next="N999"),
        ]
        for change in changes:
            with self.subTest(change=change):
                ms = copy.deepcopy(self.modules)
                change(ms)
                self.assertTrue(validate_links(self.l1, ms))


if __name__ == "__main__":
    unittest.main()
