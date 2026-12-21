"""Structural checks for the current Task flow specification."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'framework' / 'current'


class FlowRules(unittest.TestCase):
    def test_types_and_entry(self):
        plan = json.loads((ROOT / 'modules/plan.json').read_text())
        ops = {f['id']: f for f in plan['function']['operations']}
        task = next(e for e in plan['definition']['elements'] if e['id'] == 'D004')
        types = set(plan['task_types'])
        self.assertEqual(types, {'RESEARCH', 'IMPLEMENTATION', 'RECONCILIATION', 'REPLAN', 'REVIEW'})
        self.assertEqual(types, set(task['attrs']['type']['enum']))
        for fid in ('F010', 'F011'):
            self.assertEqual(types, set(ops[fid]['inputs']['type']['enum']))
        nodes = {s['id']: s for s in ops['F024']['flow']['steps']}
        branches = nodes['N016']['branches']
        self.assertTrue(types <= branches.keys())
        self.assertEqual(nodes[branches['REVIEW']]['name'], 'review')
        all_ops = {f['id'] for path in (ROOT / 'modules').glob('*.json')
                   for f in json.loads(path.read_text())['function']['operations']}
        for node in nodes.values():
            targets = [node[k] for k in ('next', 'success', 'failure') if k in node]
            targets += list(node.get('branches', {}).values())
            self.assertTrue(set(targets) <= nodes.keys())
            self.assertTrue(set(node.get('allowed', [])) <= all_ops)

    def test_record_and_guidance_contracts(self):
        plan = json.loads((ROOT / 'modules/plan.json').read_text())
        ops = {f['id']: f for f in plan['function']['operations']}
        self.assertIn('保留原值', ops['F020']['description'])
        self.assertIn('歷史', ops['F021']['description'])
        self.assertIn('Temp', ops['F024']['description'])
        guidance = json.loads((ROOT / 'principles.json').read_text())['input_control']['guidance']
        self.assertEqual(guidance['parallel'], 'when_independent_and_admitted')
        self.assertEqual(guidance['layout'], 'one_option_per_line')


if __name__ == '__main__':
    unittest.main()
