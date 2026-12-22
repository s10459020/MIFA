from copy import deepcopy
from unittest.mock import patch
import unittest
from .test_bootstrap import fixtures
from .bridge import load_formation, check_structure, structural_schema
from self_check import load as load_source
from .kernel import Kernel, Fault
from integrated import load as prior_load
from simulation import Invalid as PriorInvalid
from . import kernel as host

class BridgeTests(unittest.TestCase):
    def setUp(self):
        d,_=fixtures()
        self.model,self.state,self.defs=load_formation(d)
    def args(self,qty,state=None):
        return [self.model,self.state if state is None else state,'Order','order','buy',{'qty':qty},self.defs]
    def test_source_model_self_execution(self):
        k=Kernel(self.defs,10000000)
        a=self.args(1)
        direct=k.call('execute',a)
        interpreted=k.call('eval',[self.defs['execute']['body'],
                      dict(zip(self.defs['execute']['params'],a)),self.defs])
        self.assertEqual(direct,interpreted)
        self.assertEqual(direct['state']['data']['Stock']['stock'],1)
    def test_differential_sequences(self):
        k=Kernel(self.defs,10000000); state=deepcopy(self.state); prior=prior_load()
        for qty in (1,0,True,3,2,1,1,1):
            try: actual=k.call('execute',self.args(qty,state))
            except Fault: actual=None
            try: expected=prior.run('Order','order','buy',{'qty':qty})
            except PriorInvalid: expected=None
            self.assertEqual(None if actual is None else actual['value'],expected)
            if actual is not None: state=actual['state']
            self.assertEqual(state['data'],prior.state)
            for (m,p),session in prior.sessions.items():
                self.assertEqual(state['sessions'][m][p],session)
    def test_missing_binding(self):
        del self.model['bindings']['Order']['inventory']
        k=Kernel(self.defs)
        with self.assertRaises(Fault): k.call('execute',self.args(1))
    def test_self_execution_rejects_wrong_effect(self):
        self.model['modules']['Stock']['bodies']['inventory']['reserve'][0]['value']={'kind':'lit','value':2}
        k=Kernel(self.defs,10000000);a=self.args(1);original=deepcopy(self.state)
        with self.assertRaisesRegex(Fault,'postcondition'):
            k.call('eval',[self.defs['execute']['body'],dict(zip(self.defs['execute']['params'],a)),self.defs])
        self.assertEqual(self.state,original)
    def test_primitive_removal_experiment(self):
        original=host.primitive
        class Missing(RuntimeError): pass
        def workload():
            k=Kernel(self.defs,10000000); a=self.args(1)
            meta=load_source('self-model.json')
            k.call('valid_value',[{'kind':'ref','name':'Core::Model'},meta,structural_schema(meta),self.defs])
            k.call('execute',a)
            k.call('eval',[self.defs['execute']['body'],dict(zip(self.defs['execute']['params'],a)),self.defs])
            try: k.call('execute',self.args(0))
            except Fault: pass
            return set(k.used)
        basis={'get','put','keys','empty','head','tail','cons','eq','lt','sub','fail','kind'}
        self.assertEqual(workload(),basis)
        for removed in basis:
            def disabled(name,args):
                if name==removed: raise Missing(name)
                return original(name,args)
            with self.subTest(removed=removed),patch.object(host,'primitive',disabled):
                with self.assertRaises(Missing): workload()

if __name__=='__main__': unittest.main(verbosity=2)
