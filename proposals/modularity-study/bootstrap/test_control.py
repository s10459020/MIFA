from copy import deepcopy
import unittest
from .test_bootstrap import fixtures, lit, var, prim
from .bridge import load_formation
from .kernel import Kernel, Fault

def get(scope,key): return prim('get',var(scope),lit(key))
def control_fixture():
    d,_=fixtures();m,s,d=load_formation(d)
    s['data']['Stock']['remaining']=0
    body=[
      {'kind':'if','test':prim('lt',lit(0),get('args','qty')),
       'then':[
         {'kind':'set','target':'remaining','value':get('args','qty')},
         {'kind':'while','test':prim('lt',lit(0),get('local','remaining')),
          'body':[{'kind':'set','target':'stock','value':prim('sub',get('local','stock'),lit(1))},
                  {'kind':'set','target':'remaining','value':prim('sub',get('local','remaining'),lit(1))}]},
         {'kind':'return','value':get('args','qty')}],
       'else':[{'kind':'return','value':lit(0)}]},
      {'kind':'return','value':lit(-99)}]
    m['modules']['Stock']['bodies']['inventory']['reserve']=body
    return m,s,d

class ControlTests(unittest.TestCase):
    def test_nested_branch_loop_and_early_return(self):
        m,s,d=control_fixture()
        for qty in (1,2):
            k=Kernel(d,20000000)
            out=k.call('execute',[m,s,'Order','order','buy',{'qty':qty},d])
            self.assertEqual(out['value'],qty)
            self.assertEqual(out['state']['data']['Stock']['stock'],2-qty)
            self.assertEqual(out['state']['data']['Stock']['remaining'],0)
        self.assertEqual(s['data']['Stock']['stock'],2)
    def test_self_interpreted_control(self):
        m,s,d=control_fixture();a=[m,s,'Order','order','buy',{'qty':1},d]
        k=Kernel(d,100000000)
        direct=k.call('execute',a)
        meta=k.call('eval',[d['execute']['body'],dict(zip(d['execute']['params'],a)),d])
        self.assertEqual(meta,direct)
    def test_invalid_unreached_branch_rejected(self):
        m,s,d=control_fixture()
        m['modules']['Stock']['bodies']['inventory']['reserve'][0]['else']=[{'kind':'unknown'}]
        self.assertFalse(Kernel(d,20000000).call('valid_model',[m,d]))
    def test_missing_return_path_rejected(self):
        m,s,d=control_fixture()
        m['modules']['Stock']['bodies']['inventory']['reserve']=[
            {'kind':'if','test':lit(True),'then':[{'kind':'return','value':lit(1)}],'else':[]}]
        self.assertFalse(Kernel(d,20000000).call('valid_model',[m,d]))
    def test_non_boolean_branch(self):
        m,s,d=control_fixture()
        m['modules']['Stock']['bodies']['inventory']['reserve'][0]['test']=lit(1)
        with self.assertRaisesRegex(Fault,'boolean required'):
            Kernel(d,20000000).call('execute',[m,s,'Order','order','buy',{'qty':1},d])
    def test_nonterminating_loop_budget(self):
        m,s,d=control_fixture()
        m['modules']['Stock']['bodies']['inventory']['reserve']=[
            {'kind':'while','test':lit(True),'body':[]},{'kind':'return','value':lit(1)}]
        before=deepcopy(s)
        with self.assertRaisesRegex(Fault,'budget exhausted'):
            Kernel(d,100000).call('execute',[m,s,'Order','order','buy',{'qty':1},d])
        self.assertEqual(s,before)
    def test_failure_after_loop_rolls_back(self):
        m,s,d=control_fixture()
        m['modules']['Stock']['bodies']['inventory']['reserve'][0]['then'][-1]={'kind':'return','value':lit(0)}
        before=deepcopy(s)
        with self.assertRaisesRegex(Fault,'postcondition'):
            Kernel(d,20000000).call('execute',[m,s,'Order','order','buy',{'qty':1},d])
        self.assertEqual(s,before)

if __name__=='__main__': unittest.main(verbosity=2)
