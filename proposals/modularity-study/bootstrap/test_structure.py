from copy import deepcopy
import unittest
from .bridge import check_structure, structural_schema
from .kernel import Kernel, Fault
from .test_bootstrap import fixtures
from self_check import load

class StructuralSemanticsTests(unittest.TestCase):
    def setUp(self):
        self.d,_=fixtures()
        self.meta=load('self-model.json')
        self.actual=load('formation-model.json')
    def test_self_description_self_interpreted(self):
        self.assertTrue(check_structure(self.meta,self.meta,self.d,interpreted=True))
    def test_formation_self_interpreted(self):
        self.assertTrue(check_structure(self.actual,self.meta,self.d,interpreted=True))
    def test_required_field(self):
        del self.actual['modules']['Stock']['provides']['inventory']['contract']
        self.assertFalse(check_structure(self.actual,self.meta,self.d))
        self.assertFalse(check_structure(self.actual,self.meta,self.d,interpreted=True))
    def test_extra_field_and_type(self):
        for change in ('extra','wrong_type'):
            value=deepcopy(self.actual)
            if change=='extra': value['modules']['Order']['dependencies']=[]
            else: value['modules']['Stock']['state']['stock']=True
            self.assertFalse(check_structure(value,self.meta,self.d))
    def test_optional_fields(self):
        self.assertNotIn('view',self.actual['modules']['Order']['provides']['order'])
        self.assertTrue(check_structure(self.actual,self.meta,self.d))

    def test_parser_and_schema_agree_with_prior(self):
        k=Kernel(self.d,20000000)
        self.assertEqual(k.call('schema',[self.meta]),structural_schema(self.meta))
        self.assertEqual(k.call('parse_complete',['Map<List<Core::Type>>']),
            {'kind':'map','item':{'kind':'list','item':{'kind':'ref','name':'Core::Type'}}})
    def test_malformed_and_unknown_types(self):
        k=Kernel(self.d,20000000)
        for text in ('Map<Int','Int>','Map<>','List<Int>>','Map'):
            with self.subTest(text=text),self.assertRaises(Fault): k.call('parse_complete',[text])
        self.meta['modules']['Core']['types']['Field']['fields']['type']['type']='Missing'
        self.assertFalse(k.call('validate_source',[self.meta,self.meta,self.d]))
    def test_full_source_validation_self_interpreted(self):
        k=Kernel(self.d,100000000)
        a=[self.meta,self.meta,self.d]
        env=dict(zip(self.d['validate_source']['params'],a))
        self.assertTrue(k.call('eval',[self.d['validate_source']['body'],env,self.d]))
        self.assertTrue(k.call('validate_source',[self.actual,self.meta,self.d]))

if __name__=='__main__': unittest.main(verbosity=2)
