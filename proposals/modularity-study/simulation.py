"""Experimental module contracts and composition. No external I/O."""
from dataclasses import dataclass
from copy import deepcopy
import unittest

@dataclass(frozen=True)
class Contract:
    name: str
    inputs: tuple
    output: str
    conditions: str

@dataclass
class Module:
    provides: dict   # port name -> Contract
    requires: dict   # port name -> Contract
    implementations: dict  # provided port -> function
    initial: dict

class Invalid(ValueError):
    pass

class System:
    def __init__(self, modules, bindings):
        self.modules = modules
        self.bindings = {}
        for name, mod in modules.items():
            if set(mod.implementations) != set(mod.provides):
                raise Invalid('provided contract has no unique implementation: '+name)
        for consumer, port, provider, offered in bindings:
            key = (consumer, port)
            if key in self.bindings:
                raise Invalid('duplicate binding')
            try:
                need = modules[consumer].requires[port]
                offer = modules[provider].provides[offered]
            except KeyError as e:
                raise Invalid('unknown endpoint') from e
            if need != offer:
                raise Invalid('contract mismatch')
            self.bindings[key] = (provider, offered)
        expected = {(n,p) for n,m in modules.items() for p in m.requires}
        if expected != set(self.bindings):
            raise Invalid('unbound requirement')
        self.state = {n:deepcopy(m.initial) for n,m in modules.items()}
        self.trace = []

    def run(self, module, port, args):
        staged = deepcopy(self.state)
        trace = []
        def invoke(name, offered, values, depth=0):
            if depth > 32:
                raise Invalid('call depth exceeded')
            mod = self.modules[name]
            contract = mod.provides[offered]
            validate(contract.inputs, values)
            if contract.conditions == 'nonnegative' and any(v < 0 for v in values):
                raise Invalid('precondition')
            trace.append((name,offered))
            def required(req, inputs):
                if req not in mod.requires:
                    raise Invalid('undeclared requirement')
                n,p = self.bindings[(name,req)]
                return invoke(n,p,inputs,depth+1)
            result = mod.implementations[offered](staged[name], values, required)
            validate((contract.output,), (result,))
            return result
        result = invoke(module,port,args)
        self.state, self.trace = staged, trace
        return result

def validate(types, values):
    classes = {'int':int, 'text':str, 'bool':bool}
    if len(types) != len(values) or any(type(v) is not classes[t] for t,v in zip(types,values)):
        raise Invalid('type mismatch')

TOTAL = Contract('Total', ('int',), 'int', 'nonnegative')
QUOTE = Contract('Quote', ('int',), 'int', 'nonnegative')
def fixture():
    def total(state, args, required):
        state['calls'] += 1
        return args[0]*2
    def quote(state, args, required):
        return required('total',args)+1
    return {
        'Price':Module({'total':TOTAL},{},{'total':total},{'calls':0}),
        'Order':Module({'quote':QUOTE},{'total':TOTAL},{'quote':quote},{})
    }, [('Order','total','Price','total')]

class Simulation(unittest.TestCase):
    def test_composition(self):
        m,b=fixture(); s=System(m,b)
        self.assertEqual(s.run('Order','quote',(3,)),7)
        self.assertEqual(s.trace,[('Order','quote'),('Price','total')])
        self.assertEqual(s.state['Price']['calls'],1)
    def test_missing(self):
        m,b=fixture()
        with self.assertRaises(Invalid): System(m,[])
    def test_duplicate(self):
        m,b=fixture()
        with self.assertRaises(Invalid): System(m,b+b)
    def test_wrong_contract(self):
        m,b=fixture(); m['Price'].provides['total']=QUOTE
        with self.assertRaises(Invalid): System(m,b)
    def test_wrong_endpoint(self):
        m,b=fixture()
        with self.assertRaises(Invalid): System(m,[('Order','total','Price','private')])
    def test_precondition(self):
        m,b=fixture(); s=System(m,b)
        with self.assertRaises(Invalid): s.run('Order','quote',(-1,))
        self.assertEqual(s.state['Price']['calls'],0)
    def test_rollback(self):
        m,b=fixture(); m['Order'].implementations['quote']=lambda s,a,r: str(r('total',a))
        s=System(m,b)
        with self.assertRaises(Invalid): s.run('Order','quote',(1,))
        self.assertEqual(s.state['Price']['calls'],0)
    def test_undeclared(self):
        m,b=fixture(); m['Order'].implementations['quote']=lambda s,a,r:r('hidden',a)
        with self.assertRaises(Invalid): System(m,b).run('Order','quote',(1,))
    def test_implementation_missing(self):
        m,b=fixture(); m['Price'].implementations.clear()
        with self.assertRaises(Invalid): System(m,b)
    def test_type(self):
        m,b=fixture()
        with self.assertRaises(Invalid): System(m,b).run('Order','quote',(True,))

if __name__ == '__main__':
    unittest.main(verbosity=2)
