import copy
import json
import unittest
from validate_l1 import CURRENT, BASELINE, validate_document

class RepresentationTests(unittest.TestCase):
    def setUp(self):
        self.l1=json.loads((CURRENT/'principles.json').read_text())
        self.schema=json.loads(BASELINE.read_text())

    def test_mapping_required(self):
        for mutate in [
            lambda x:x.pop('representation'),
            lambda x:x['representation']['structure'].update(element='activity'),
            lambda x:x['representation']['behavior'].update(flow='class'),
            lambda x:x['representation'].update(source='UML XMI'),
            lambda x:x['representation'].pop('meta'),
            lambda x:x['representation']['meta'].update(order_source='missing.path'),
            lambda x:x['representation'].update(rules=[]),
        ]:
            candidate=copy.deepcopy(self.l1)
            mutate(candidate)
            self.assertTrue(validate_document(candidate,self.schema))

    def test_mapping_preserves_mifa_semantics(self):
        self.assertEqual(self.l1['representation']['source'],'MIFA JSON')
        self.assertEqual(self.l1['representation']['behavior']['flow'],'activity')
        self.assertEqual(self.l1['execution']['flow_commit'],'per_operation')
        self.assertEqual(self.l1['inheritance']['parent']['order'],'ordered_postorder_unique')

if __name__=='__main__':
    unittest.main()
