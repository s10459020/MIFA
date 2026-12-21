import copy
import json
import unittest
from jsonschema import Draft202012Validator
from validate_l1 import CURRENT, BASELINE, validate, validate_document

class L1Tests(unittest.TestCase):
    def setUp(self):
        self.l1 = json.loads((CURRENT / "principles.json").read_text())
        self.schema = json.loads(BASELINE.read_text())

    def test_l0_validates_l1(self):
        Draft202012Validator.check_schema(self.schema)
        self.assertEqual(validate_document(self.l1, self.schema), [])
        self.assertEqual(validate(), [])
        self.assertNotIn("zero_rule", self.l1)

    def test_invalid_l1(self):
        for mutate in [
            lambda d: d.update(zero_rule={}),
            lambda d: d.pop("execution"),
            lambda d: d.update(version="0.1.12"),
            lambda d: d.update(status="active"),
            lambda d: d.update(modules=[]),
            lambda d: d.update(structure=[]),
            lambda d: d.update(mode_rules={}),
            lambda d: d.update(progress="L2 only"),
            lambda d: d.update(scope="L2 only"),
        ]:
            with self.subTest(mutate=mutate):
                candidate = copy.deepcopy(self.l1)
                mutate(candidate)
                self.assertTrue(validate_document(candidate, self.schema))

if __name__ == "__main__":
    unittest.main()
