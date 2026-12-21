"""Checks for the L1 structural view source and signature declarations."""
import copy
import json
import unittest
from validate_l1 import CURRENT, BASELINE, validate_document

class RepresentationTests(unittest.TestCase):
    def setUp(self):
        self.l1 = json.loads((CURRENT/'principles.json').read_text())
        self.schema = json.loads(BASELINE.read_text())

    def test_state_free(self):
        self.assertFalse(set(self.l1) & {'version', 'status', 'modules', 'structure', 'representation'})

    def test_ordered_parameters(self):
        sig = self.l1['expressions']['eq']
        self.assertEqual([p['name'] for p in sig['parameters']], ['left', 'right'])
        for field in ['inputs', 'order', 'optional']:
            candidate = copy.deepcopy(self.l1)
            candidate['expressions']['eq'][field] = []
            self.assertTrue(validate_document(candidate, self.schema))

    def test_activity_source(self):
        self.assertTrue(self.schema['properties']['execution']['properties']['order']['x-uml-activity'])
        self.assertEqual(self.l1['execution']['flow_commit'], 'per_operation')

if __name__ == '__main__':
    unittest.main()
