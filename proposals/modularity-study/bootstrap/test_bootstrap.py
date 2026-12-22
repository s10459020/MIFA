import json
from copy import deepcopy
from pathlib import Path
import unittest
from .kernel import Kernel, Fault, primitive

HERE=Path(__file__).parent
def fixtures():
    d=json.loads((HERE/'semantics.json').read_text())
    s=json.loads((HERE/'scenario.json').read_text())
    d.update(s['predicates'])
    return d,s

def lit(v): return {'kind':'lit','value':v}
def var(n): return {'kind':'var','name':n}
def args(*xs): return {'kind':'arguments','items':list(xs)}
def prim(n,*xs): return {'kind':'prim','name':lit(n),'args':args(*xs)}
def call(n,*xs): return {'kind':'call','name':lit(n),'args':args(*xs)}

class BootstrapTests(unittest.TestCase):
    def setUp(self): self.d,self.s=fixtures()
    def kernel(self): return Kernel(self.d,10000000)
    def test_language_self_interpretation(self):
        samples=[
          (lit(7),{}),
          (var('x'),{'x':3}),
          ({'kind':'if','test':lit(False),'then':var('absent'),'else':lit(9)},{}),
          ({'kind':'let','name':'x','value':lit(4),'body':prim('sub',var('x'),lit(1))},{}),
          (call('contains',lit([1,2,3]),lit(2)),{}),
          (prim('put',lit({}),lit('x'),lit(2)),{}),
          (args(lit(1),lit(2)),{})]
        for node,env in samples:
            with self.subTest(node=node):
                k=self.kernel()
                direct=k.evaluate(node,env)
                self.assertEqual(k.call('eval',[node,env,self.d]),direct)
                self.assertEqual(k.call('eval',[self.d['eval']['body'],
                    {'node':node,'env':env,'defs':self.d},self.d]),direct)
    def test_self_execute_module_composition(self):
        k=self.kernel()
        self.assertTrue(k.call('valid_model',[self.s['model'],self.d]))
        a=[self.s['model'],self.s['state'],'Order','order','buy',{'qty':1},self.d]
        direct=k.call('invoke',a)
        env=dict(zip(self.d['invoke']['params'],a))
        meta=k.call('eval',[self.d['invoke']['body'],env,self.d])
        self.assertEqual(direct,meta)
        self.assertEqual(meta['value'],1)
        self.assertEqual(meta['state']['data']['Stock']['stock'],1)
        self.assertEqual(self.s['state']['data']['Stock']['stock'],2)
        self.assertEqual(meta['state']['sessions']['Stock']['inventory'],'closed')
    def test_self_validate_model(self):
        k=self.kernel()
        a=[self.s['model'],self.d]
        direct=k.call('valid_model',a)
        meta=k.call('eval',[self.d['valid_model']['body'],dict(zip(self.d['valid_model']['params'],a)),self.d])
        self.assertTrue(direct)
        self.assertEqual(meta,direct)
    def test_postcondition_failure_and_no_mutation(self):
        self.s['model']['modules']['Stock']['bodies']['inventory']['reserve'][0]['value']=lit(2)
        before=deepcopy(self.s['state'])
        a=[self.s['model'],self.s['state'],'Order','order','buy',{'qty':1},self.d]
        k=self.kernel()
        with self.assertRaisesRegex(Fault,'postcondition'): k.call('invoke',a)
        with self.assertRaisesRegex(Fault,'postcondition'):
            k.call('eval',[self.d['invoke']['body'],dict(zip(self.d['invoke']['params'],a)),self.d])
        self.assertEqual(self.s['state'],before)
    def test_protocol_and_precondition(self):
        k=self.kernel()
        with self.assertRaises(Fault):
            k.call('invoke',[self.s['model'],self.s['state'],'Stock','inventory','reserve',{'qty':1},self.d])
        with self.assertRaisesRegex(Fault,'precondition'):
            k.call('invoke',[self.s['model'],self.s['state'],'Order','order','buy',{'qty':0},self.d])
    def test_binding_validation(self):
        self.s['model']['modules']['Order']['requires']['inventory']='Order'
        self.assertFalse(self.kernel().call('valid_model',[self.s['model'],self.d]))
    def test_missing_implementation(self):
        del self.s['model']['modules']['Stock']['bodies']['inventory']
        self.assertFalse(self.kernel().call('valid_model',[self.s['model'],self.d]))
    def test_refinement_cases(self):
        k=self.kernel()
        need={'a':['ok','retry'],'b':['ok']}
        good={'a':['ok'],'b':['ok']}
        bad={'a':['ok'],'b':['wrong']}
        self.assertTrue(k.call('refines_cases',[['a','b'],need,good]))
        self.assertFalse(k.call('refines_cases',[['a','b'],need,bad]))
        self.assertFalse(k.call('refines_cases',[['a','b'],need,{'a':[],'b':['ok']}]))
    def test_error_and_scope(self):
        k=self.kernel()
        node={'kind':'let','name':'x','value':lit(1),'body':var('x')}
        self.assertEqual(k.evaluate(node,{'x':9}),1)
        with self.assertRaises(Fault): k.evaluate(var('missing'),{})
        with self.assertRaises(Fault): k.call('eval',[var('missing'),{},self.d])
        with self.assertRaises(Fault): k.evaluate({'kind':'if','test':lit(1),'then':lit(2),'else':lit(3)},{})
    def test_duplicate_parameters(self):
        self.d['bad']={'params':['x','x'],'body':var('x')}
        with self.assertRaisesRegex(Fault,'duplicate parameter'): self.kernel().call('bad',[1,2])
        k=self.kernel()
        with self.assertRaisesRegex(Fault,'duplicate parameter'): k.call('dispatch',['bad',[1,2],self.d])
    def test_budget(self):
        self.d['loop']={'params':[],'body':call('loop')}
        with self.assertRaises(Fault): Kernel(self.d,30).call('loop',[])
    def test_primitive_boundaries(self):
        self.assertFalse(primitive('eq',[[True],[1]]))
        with self.assertRaises(Fault): primitive('sub',[True,1])
        with self.assertRaises(Fault): primitive('unknown',[])
        self.assertEqual(primitive('keys',[{'a':1}]),['a'])

if __name__=='__main__': unittest.main()
