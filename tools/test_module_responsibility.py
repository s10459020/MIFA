from l1_source import load_projection
import copy
import json
import tempfile
import unittest
from pathlib import Path
from validate_l1 import CURRENT, BASELINE, validate_document, validate_module_files
from validate_links import validate_links, validate_module_sections


class ModuleResponsibility(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.l1 = load_projection(CURRENT)
        cls.schema = json.loads(BASELINE.read_text())
        cls.modules = [json.loads((CURRENT / f).read_text()) for f in cls.l1['modules']]

    def test_declared_files(self):
        self.assertEqual(validate_module_files(CURRENT, self.l1['modules']), [])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'modules').mkdir()
            (root / 'modules/extra.json').write_text('{}')
            errors = validate_module_files(root, ['modules/missing.json'])
            self.assertEqual(len(errors), 2)

    def test_unowned_section(self):
        m = copy.deepcopy(self.modules[0])
        m['operations'] = []
        self.assertTrue(validate_module_sections(m))
        m.pop('operations')
        m['function']['unowned'] = []
        self.assertTrue(validate_module_sections(m))

    def test_missing_rule(self):
        p = copy.deepcopy(self.l1)
        del p['module_rules']['responsibility']
        self.assertTrue(validate_document(p, self.schema))

    def test_cross_module_reference(self):
        ms = copy.deepcopy(self.modules)
        ms[2]['parents'].append('Outcome')
        self.assertTrue(validate_links(self.l1, ms))
        ms = copy.deepcopy(self.modules)
        ms[2]['function']['operations'][0]['inputs']['bad'] = {'ref': 'D999'}
        self.assertTrue(validate_links(self.l1, ms))

    def test_semantic_review_remains_required(self):
        ms = copy.deepcopy(self.modules)
        duplicate = copy.deepcopy(ms[3]['function']['operations'][6])
        duplicate.update(id='F033', name='duplicate_progress')
        ms[3]['function']['operations'].append(duplicate)
        # Structural validity cannot establish a distinct responsibility.
        self.assertEqual(validate_links(self.l1, ms), [])
        self.assertIn('重疊', self.l1['module_rules']['responsibility'])
        self.assertIn('審查者', self.l1['module_rules']['review'])


if __name__ == '__main__':
    unittest.main()
