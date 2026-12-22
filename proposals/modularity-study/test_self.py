from copy import deepcopy
import unittest
from self_check import load, check_model, validate, definitions, reachable_types, Invalid
from formation_run import example

class SelfTests(unittest.TestCase):
    def setUp(self):
        self.meta=load('self-model.json')
        self.actual=load('formation-model.json')
    def test_self_description(self):
        self.assertTrue(check_model(self.meta,self.meta))
        self.assertEqual(set(definitions(self.meta)),reachable_types(self.meta))
    def test_formation(self):
        self.assertTrue(check_model(self.actual,self.meta))
        e=example()
        self.assertEqual(e.run('Order','order','buy',{'qty':1}),1)
        self.assertEqual(e.state['Stock']['stock'],1)
    def test_missing_required_field(self):
        del self.actual['modules']['Stock']['provides']['inventory']['contract']
        with self.assertRaises(Invalid): check_model(self.actual,self.meta)
    def test_self_schema_change_rejects_existing_instances(self):
        del self.meta['modules']['Core']['types']['Field']['fields']['type']
        with self.assertRaises(Invalid): check_model(self.meta,self.meta)
    def test_unknown_definition(self):
        self.meta['modules']['Core']['types']['Field']['fields']['type']['type']='Missing'
        with self.assertRaises(Invalid): check_model(self.meta,self.meta)
    def test_duplicate_derived_dependency(self):
        self.actual['modules']['Order']['dependencies']=['Stock']
        with self.assertRaises(Invalid): check_model(self.actual,self.meta)
    def test_private_state_view(self):
        self.actual['modules']['Stock']['provides']['inventory']['view']['stock']='secret'
        with self.assertRaises(Invalid): check_model(self.actual,self.meta)
    def test_undeclared_requirement(self):
        self.actual['modules']['Order']['behaviors']['order.buy']['steps'][0]['target']='hidden.open'
        with self.assertRaises(Invalid): check_model(self.actual,self.meta)
    def test_missing_implementation(self):
        del self.actual['modules']['Stock']['behaviors']['inventory.close']
        with self.assertRaises(Invalid): check_model(self.actual,self.meta)
    def test_missing_binding(self):
        self.actual['bindings']=[]
        with self.assertRaises(Invalid): check_model(self.actual,self.meta)
    def test_duplicate_binding(self):
        self.actual['bindings']*=2
        with self.assertRaises(Invalid): check_model(self.actual,self.meta)
    def test_unused_type_is_detectable(self):
        self.meta['modules']['Core']['types']['Unused']={'fields':{}}
        self.assertNotIn('Core::Unused',reachable_types(self.meta))
    def test_no_runtime_claim_for_invalid_effect(self):
        # Structural validity alone cannot establish the behavior's postcondition.
        self.actual['modules']['Stock']['behaviors']['inventory.reserve']['steps'][0]['value']='local_stock'
        self.assertTrue(check_model(self.actual,self.meta))
        from formation_run import compile_model
        from simulation import Invalid as RuntimeInvalid
        e=compile_model(self.actual,self.meta,load('execution-profile.json'))
        with self.assertRaisesRegex(RuntimeInvalid,'postcondition'):
            e.run('Order','order','buy',{'qty':1})
        self.assertEqual(e.state['Stock']['stock'],2)

if __name__=='__main__': unittest.main(verbosity=2)
