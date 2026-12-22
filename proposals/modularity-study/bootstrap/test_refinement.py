from copy import deepcopy
from itertools import product
import unittest
from .test_bootstrap import fixtures
from .bridge import load_formation
from .kernel import Kernel, Fault

def finite_fixture():
    d,_=fixtures()
    model,state,d=load_formation(d)
    base=deepcopy(model['contracts']['Stock::Inventory'])
    def table(minimum):
        c=deepcopy(base); c['table']=True
        for op,spec in c['operations'].items():
            inputs={'qty':'Int'} if op=='reserve' else {}
            spec.clear()
            spec['signature']={'inputs':inputs,'result':'Int','state':{'stock':'Int'}}
            rows=[]
            for stock,qty in product(range(3),range(3)):
                if op!='reserve' and qty: continue
                if op=='reserve' and not minimum<=qty<=stock: continue
                a={'qty':qty} if op=='reserve' else {}
                rows.append({'before':{'stock':stock},'args':a,
                             'outcomes':[{'value':qty if op=='reserve' else 0,
                                          'state':{'stock':stock-qty if op=='reserve' else stock}}]})
            spec['cases']=rows
        return c
    model['contracts']['Stock::Inventory']=table(0)
    model['contracts']['Order::NeedInventory']=table(1)
    model['modules']['Order']['requires']['inventory']='Order::NeedInventory'
    return model,state,d

class RefinementTests(unittest.TestCase):
    def setUp(self): self.m,self.s,self.d=finite_fixture()
    def kernel(self): return Kernel(self.d,20000000)
    def compatible(self):
        return self.kernel().call('compatible_contracts',[self.m,'Order::NeedInventory','Stock::Inventory',self.d])
    def test_weaker_precondition_and_execution(self):
        self.assertTrue(self.compatible())
        k=self.kernel()
        out=k.call('execute',[self.m,self.s,'Order','order','buy',{'qty':1},self.d])
        self.assertEqual(out['value'],1)
        self.assertEqual(out['state']['data']['Stock']['stock'],1)
    def test_stronger_precondition(self):
        rows=self.m['contracts']['Stock::Inventory']['operations']['reserve']['cases']
        rows[:]=[r for r in rows if not (r['before']['stock']==2 and r['args']['qty']==2)]
        self.assertFalse(self.compatible())
        with self.assertRaises(Fault):
            self.kernel().call('execute',[self.m,self.s,'Order','order','buy',{'qty':1},self.d])
    def test_wrong_public_effect(self):
        rows=self.m['contracts']['Stock::Inventory']['operations']['reserve']['cases']
        next(r for r in rows if r['before']['stock']==2 and r['args']['qty']==1)['outcomes'][0]['state']['stock']=2
        self.assertFalse(self.compatible())
    def test_signature_mismatch(self):
        self.m['contracts']['Stock::Inventory']['operations']['reserve']['signature']['result']='Text'
        self.assertFalse(self.compatible())
    def test_protocol_mismatch(self):
        del self.m['contracts']['Stock::Inventory']['transitions']['open']['reserve']
        self.assertFalse(self.compatible())
    def test_duplicate_rows_rejected(self):
        rows=self.m['contracts']['Stock::Inventory']['operations']['reserve']['cases']
        rows.append(deepcopy(rows[0]))
        self.assertFalse(self.kernel().call('valid_model',[self.m,self.d]))
    def test_self_interpreted_refinement(self):
        k=self.kernel()
        a=[self.m,'Order::NeedInventory','Stock::Inventory',self.d]
        direct=k.call('compatible_contracts',a)
        env=dict(zip(self.d['compatible_contracts']['params'],a))
        self.assertEqual(k.call('eval',[self.d['compatible_contracts']['body'],env,self.d]),direct)

    def test_required_precondition_enforced(self):
        step=self.m['modules']['Order']['bodies']['order']['buy'][1]
        step['args']={'kind':'lit','value':{'qty':0}}
        with self.assertRaisesRegex(Fault,'required precondition'):
            self.kernel().call('execute',[self.m,self.s,'Order','order','buy',{'qty':1},self.d])
    def test_self_execute_refined_contract(self):
        k=Kernel(self.d,100000000)
        a=[self.m,self.s,'Order','order','buy',{'qty':1},self.d]
        direct=k.call('execute',a)
        meta=k.call('eval',[self.d['execute']['body'],dict(zip(self.d['execute']['params'],a)),self.d])
        self.assertEqual(direct,meta)
    def test_all_finite_provider_cases(self):
        k=self.kernel()
        self.assertTrue(k.call('valid_model',[self.m,self.d]))
        ops=self.m['contracts']['Stock::Inventory']['operations']
        for op,spec in ops.items():
            for row in spec['cases']:
                state=deepcopy(self.s)
                state['data']['Stock']['stock']=row['before']['stock']
                state['sessions']['Stock']['inventory']='closed' if op=='open' else 'open'
                result=k.call('invoke',[self.m,state,'Stock','inventory',op,row['args'],self.d])
                observed={'value':result['value'],'state':result['state']['data']['Stock']}
                self.assertIn(observed,row['outcomes'])
    def test_implementation_violation_detected(self):
        self.m['modules']['Stock']['bodies']['inventory']['reserve'][0]['value']={'kind':'lit','value':2}
        state=deepcopy(self.s)
        state['sessions']['Stock']['inventory']='open'
        with self.assertRaisesRegex(Fault,'postcondition'):
            self.kernel().call('invoke',[self.m,state,'Stock','inventory','reserve',{'qty':1},self.d])
        self.assertEqual(state['data']['Stock']['stock'],2)
    def test_invalid_typed_outcome(self):
        rows=self.m['contracts']['Stock::Inventory']['operations']['reserve']['cases']
        rows[0]['outcomes'][0]['value']=True
        self.assertFalse(self.kernel().call('valid_model',[self.m,self.d]))

if __name__=='__main__': unittest.main(verbosity=2)
