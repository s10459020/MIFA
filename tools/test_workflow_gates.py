"""Check the proposed gates' graph structure and rejection paths."""
import json
import unittest
from pathlib import Path

CURRENT = Path(__file__).resolve().parents[1] / 'framework/current'


def reachable(flow, start, target, excluded=()):
    nodes = {n['id']: n for n in flow['steps']}
    pending, seen = [start], set()
    while pending:
        key = pending.pop()
        if key in seen or key in excluded:
            continue
        if key == target:
            return True
        seen.add(key)
        node = nodes[key]
        pending.extend(node[k] for k in ('next', 'success', 'failure') if k in node)
        pending.extend(node.get('branches', {}).values())
    return False


class WorkflowGates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        plan = json.loads((CURRENT / 'modules/plan.json').read_text())
        cls.flows = {f['id']: f['flow'] for f in plan['function']['operations'] if 'flow' in f}

    def test_context_gate(self):
        f = self.flows['F023']
        self.assertTrue(reachable(f, 'N008', 'N010'))
        self.assertFalse(reachable(f, 'N008', 'N010', ('N030',)))
        self.assertFalse(reachable(f, 'N032', 'N010', ('N033',)))
        self.assertEqual(next(n for n in f['steps'] if n['id']=='N032')['branches']['pending'], 'N013')

    def test_suspension_gate(self):
        f = self.flows['F024']
        self.assertTrue(reachable(f, 'N015', 'N023'))
        self.assertFalse(reachable(f, 'N015', 'N023', ('N034',)))
        branches = next(n for n in f['steps'] if n['id']=='N034')['branches']
        self.assertEqual(branches['paused'], 'N025')
        self.assertEqual(branches['unknown'], 'N026')
