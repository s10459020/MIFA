"""Check the Outcome planning contract and its declared paths."""
import json
import unittest
from validate_l1 import CURRENT
from test_workflow_gates import reachable


class OutcomePlanning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads((CURRENT / 'modules/plan.json').read_text())
        cls.outcome = json.loads((CURRENT / 'modules/outcome.json').read_text())
        cls.ops = {o['id']: o for o in cls.outcome['function']['operations']}
        cls.flow = cls.ops['F032']['flow']
        cls.nodes = {n['id']: n for n in cls.flow['steps']}

    def test_dependency_and_entry(self):
        self.assertNotIn('Outcome', self.plan['parents'])
        self.assertIn('Plan', self.outcome['parents'])
        self.assertNotIn('flow_only', self.ops['F032'])
        self.assertTrue(next(o for o in self.plan['function']['operations']
                             if o['id'] == 'F023')['flow_only'])
        self.assertEqual(self.nodes['N003']['allowed'], ['F023'])
        self.assertEqual(self.ops['F032']['inputs'], {'purpose': 'Text'})
        self.assertIn({'id': 'C027', 'operation': 'F032',
                       'require': {'nonblank': '$input.purpose'}},
                      self.outcome['constraint']['rules'])

    def test_no_change_without_coverage_evidence(self):
        branches = self.nodes['N002']['branches']
        self.assertEqual(self.nodes[branches['unknown']]['result'], 'UNKNOWN')
        self.assertEqual(self.nodes[branches['covered']]['result'], 'DONE')
        self.assertEqual(self.nodes[branches['blocked']]['result'], 'BLOCKED')
        self.assertTrue(reachable(self.flow, 'N001', 'N003'))
        self.assertFalse(reachable(self.flow, 'N001', 'N003', ('N002',)))
        self.assertFalse(reachable(self.flow, branches['unknown'], 'N003'))
        self.assertFalse(reachable(self.flow, branches['covered'], 'N003'))

    def test_recheck_and_no_implicit_completion(self):
        self.assertEqual(self.nodes['N003']['failure'], 'N007')
        self.assertEqual(self.nodes['N003']['success'], 'N004')
        self.assertFalse(reachable(self.flow, 'N003', 'N006', ('N005',)))
        self.assertEqual(self.nodes['N005']['branches']['remaining'], 'N008')
        self.assertEqual(self.nodes['N005']['branches']['unknown'], 'N007')
        self.assertEqual([n['allowed'] for n in self.nodes.values()
                          if n['kind'] == 'call'], [['F023']])
        self.assertFalse(any(n['kind'] == 'call' for n in self.plan['function']['operations']
                             if 'kind' in n))
        plan_flow = next(o for o in self.plan['function']['operations'] if o['id'] == 'F023')['flow']
        plan_nodes = {n['id']: n for n in plan_flow['steps']}
        self.assertEqual(plan_nodes['N032']['branches']['pending'], 'N013')
        self.assertFalse(reachable(plan_flow, 'N032', 'N010', ('N033',)))
        self.assertFalse(any('F029' in n.get('allowed', []) for n in self.nodes.values()))


if __name__ == '__main__':
    unittest.main()
