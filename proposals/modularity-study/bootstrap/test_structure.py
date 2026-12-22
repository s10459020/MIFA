from copy import deepcopy
import unittest
from .bridge import check_structure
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

if __name__=='__main__': unittest.main(verbosity=2)
