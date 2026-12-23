from copy import deepcopy
from itertools import permutations
from pathlib import Path
import unittest

from engine import Engine, Execution, Formation, Invalid, Limit, load, loads

ROOT = Path(__file__).resolve().parent
SCHEMA = load(ROOT / 'schema.yaml')
RULES = load(ROOT / 'rules.yaml')
BASE, A, B, C = [load(ROOT / 'examples' / (n + '.yaml')) for n in ('base', 'a', 'b', 'c')]

def engine(*modules):
    return Engine(SCHEMA, RULES, modules)

def func(inputs, result, body, redefines=None, requires=None, ensures=None):
    return dict(inputs=inputs, result=result, body=body, redefines=redefines or [],
                requires=requires or [], ensures=ensures or [])

def module(name, extends=None, types=None, functions=None):
    return dict(kind='module', name=name, extends=extends or [],
                types=types or {}, functions=functions or {})

def lit(x): return {'literal': x}
def var(x): return {'var': x}
def op(n, *xs): return {'op': [n, *xs]}
def ret(x): return {'return': x}
def call(n, **args): return {'call': {'name': n, 'args': args}}

class CandidateTests(unittest.TestCase):
    def test_all_orders_and_diamond(self):
        for order in permutations([BASE, A, B, C]):
            e = engine(*order)
            for name in e.modules: e.form(name)
            self.assertEqual(e.run('C', 'calc.run', {'x': 4, 'y': 8}), 25)
            self.assertEqual(e.form('C').types['math.Kind'].value['values'], ['X', 'Y', 'Z'])

    def test_source_order_and_shared_origin(self):
        c = deepcopy(C); c['extends'].reverse()
        e = engine(BASE, A, B, c)
        self.assertEqual(e.run('C', 'math.add', {'x': 2, 'y': 3}), 5)

    def test_missing_source(self):
        with self.assertRaisesRegex(Formation, 'missing module'): engine(C).form('C')

    def test_cycle(self):
        a = deepcopy(A); a['extends'] = ['C']
        with self.assertRaisesRegex(Formation, 'source cycle'): engine(BASE, a, B, C).form('C')

    def test_duplicate_module(self):
        with self.assertRaisesRegex(Formation, 'duplicate'): engine(BASE, BASE)

    def test_independent_type_conflict(self):
        b = module('Other', types={'math.Point': {'kind':'record','fields':{'x':'Int'}}})
        with self.assertRaisesRegex(Formation, 'type conflict'):
            engine(BASE, b, module('Join', ['Base','Other'])).form('Join')

    def test_enum_branch_collision(self):
        b = deepcopy(B); b['types']['math.Kind']['values'] = ['Y']
        with self.assertRaisesRegex(Formation, 'enum conflict'): engine(BASE,A,b,C).form('C')

    def test_closed_enum(self):
        base = deepcopy(BASE); base['types']['math.Kind']['open'] = False
        with self.assertRaisesRegex(Formation, 'duplicate type'): engine(base,A).form('A')

    def test_function_conflict(self):
        x = module('Other', functions={'math.add':deepcopy(BASE['functions']['math.add'])})
        with self.assertRaisesRegex(Formation, 'function conflict'):
            engine(BASE,x,module('Join',['Base','Other'])).form('Join')

    def test_explicit_join_of_conflicting_functions(self):
        x = module('Other', functions={'math.add':deepcopy(BASE['functions']['math.add'])})
        f = deepcopy(BASE['functions']['math.add']); f['redefines'] = ['Base','Other']
        j = module('Join',['Other','Base'], functions={'math.add':f})
        self.assertEqual(engine(BASE,x,j).run('Join','math.add',{'x':3,'y':4}),7)

    def test_redefinition_requires_all_maximal_origins(self):
        a = module('Override',['Base'],functions={'math.add':{
            **deepcopy(BASE['functions']['math.add']), 'redefines':['Base']}})
        j = module('Join',['Base','Override'])
        self.assertEqual(engine(BASE,a,j).form('Join').functions['math.add'].origin,'Override')
        a['functions']['math.add']['redefines'] = []
        with self.assertRaisesRegex(Formation, 'explicit redefinition'): engine(BASE,a).form('Override')

    def test_contract_signature_change_rejected(self):
        f = deepcopy(BASE['functions']['math.add'])
        f.update(result='Text', redefines=['Base'], body=[ret(lit('x'))])
        with self.assertRaisesRegex(Formation,'incompatible contract'):
            engine(BASE,module('New',['Base'],functions={'math.add':f})).form('New')

    def test_pre_and_postconditions(self):
        f = func({'x':'Int'},'Int',[ret(var('x'))],
                 requires=[op('lt',lit(0),var('x'))],
                 ensures=[op('eq',var('result'),var('x'))])
        e = engine(module('M',functions={'n.f':f}))
        self.assertEqual(e.run('M','n.f',{'x':2}),2)
        with self.assertRaisesRegex(Execution,'precondition'): e.run('M','n.f',{'x':0})
        f['body'] = [ret(lit(0))]
        with self.assertRaisesRegex(Execution,'postcondition'):
            engine(module('M',functions={'n.f':f})).run('M','n.f',{'x':2})

    def test_ancestor_contract_is_enforced(self):
        base = module('Base',functions={'n.f':func({'x':'Int'},'Int',[ret(var('x'))],
                          ensures=[op('eq',var('result'),var('x'))])})
        f = deepcopy(base['functions']['n.f']); f.update(redefines=['Base'],body=[ret(lit(0))])
        with self.assertRaisesRegex(Execution,'postcondition'):
            engine(base,module('New',['Base'],functions={'n.f':f})).run('New','n.f',{'x':1})

    def test_enum_extension_and_contract_domains(self):
        base = module('Base', types={'n.K':{'kind':'enum','values':['X'],'open':True}},
                      functions={'n.f':func({'x':'n.K'},'Text',[ret(lit('base'))])})
        f = deepcopy(base['functions']['n.f']); f.update(redefines=['Base'],body=[ret(lit('extended'))])
        ext = module('New',['Base'],types={'n.K':{'kind':'enum_extension','values':['Y']}},
                     functions={'n.f':f})
        e = engine(base,ext)
        self.assertEqual(e.run('New','n.f',{'x':'Y'}),'extended')
        self.assertEqual(e.run('New','n.f',{'x':'X'}),'extended')
        with self.assertRaisesRegex(Execution,'input domain'): e.run('Base','n.f',{'x':'Y'})

    def test_bound_calls_use_selected_system(self):
        base = module('Base',functions={
            'n.f':func({},'Int',[ret(lit(1))]),
            'n.g':func({},'Int',[ret(call('n.f'))])})
        override = func({},'Int',[ret(lit(2))],redefines=['Base'])
        e = engine(base,module('New',['Base'],functions={'n.f':override}))
        self.assertEqual(e.run('Base','n.g',{}),1)
        self.assertEqual(e.run('New','n.g',{}),2)

    def test_invalid_type_and_return_paths(self):
        f = func({'x':'Int'},'Int',[ret(lit('bad'))])
        with self.assertRaisesRegex(Formation,'return type'): engine(module('M',functions={'n.f':f})).form('M')
        f['body'] = [{'if':{'condition':lit(True),'then':[ret(lit(1))],
                            'else':[{'let':['x2',lit(1)]}]}}]
        with self.assertRaisesRegex(Formation,'missing return'): engine(module('M',functions={'n.f':f})).form('M')

    def test_unreachable_and_scope(self):
        f = func({},'Int',[ret(lit(1)),ret(lit(2))])
        with self.assertRaisesRegex(Formation,'unreachable'): engine(module('M',functions={'n.f':f})).form('M')
        f['body'] = [{'if':{'condition':lit(True),'then':[{'let':['x',lit(1)]}],
                            'else':[{'let':['y',lit(2)]}]}},ret(var('x'))]
        with self.assertRaisesRegex(Formation,'unknown variable'): engine(module('M',functions={'n.f':f})).form('M')

    def test_immutable_map_and_missing_key(self):
        f=func({'m':'Map<Int>'},'Map<Int>',[ret(op('put',var('m'),lit('x'),lit(2)))])
        e=engine(module('M',functions={'n.f':f})); original={'x':1}
        self.assertEqual(e.run('M','n.f',{'m':original}),{'x':2});self.assertEqual(original,{'x':1})
        f=func({'m':'Map<Int>'},'Int',[ret(op('at',var('m'),lit('x')))])
        with self.assertRaisesRegex(Execution,'missing map key'):
            engine(module('M',functions={'n.f':f})).run('M','n.f',{'m':{}})

    def test_union_and_short_circuit(self):
        typ={'n.R':{'kind':'union','variants':{'ok':'Int','err':'Text'}}}
        f=func({'r':'n.R'},'Int',[{'if':{'condition':{'is':[var('r'),'ok']},
            'then':[ret({'unwrap':[var('r'),'ok']})],'else':[ret(lit(0))]}}])
        e=engine(module('M',types=typ,functions={'n.f':f}))
        self.assertEqual(e.run('M','n.f',{'r':{'tag':'ok','value':7}}),7)
        self.assertEqual(e.run('M','n.f',{'r':{'tag':'err','value':'bad'}}),0)
        bad=op('eq',op('at',{'map':{'type':'Int','items':{}}},lit('x')),lit(1))
        f=func({},'Bool',[ret(op('and',lit(False),bad))])
        self.assertFalse(engine(module('M',functions={'n.f':f})).run('M','n.f',{}))

    def test_list_index_bounds(self):
        f=func({'xs':'List<Int>','i':'Int'},'Int',[ret(op('index',var('xs'),var('i')))])
        e=engine(module('M',functions={'n.f':f}))
        self.assertEqual(e.run('M','n.f',{'xs':[9],'i':0}),9)
        with self.assertRaisesRegex(Execution,'index out'): e.run('M','n.f',{'xs':[9],'i':-1})

    def test_recursive_budget(self):
        f=func({},'Int',[ret(call('n.f'))])
        with self.assertRaises(Limit): engine(module('M',functions={'n.f':f})).run('M','n.f',{},budget=30)

    def test_invalid_input_type(self):
        with self.assertRaisesRegex(Execution,'input domain'):
            engine(BASE).run('Base','math.add',{'x':True,'y':1})

    def test_state_transition_sequence(self):
        e=engine(load(ROOT / 'examples' / 'counter.yaml'))
        initial={'count':0}; state=initial
        for delta in (3,-1,5):
            state=e.run('Counter','counter.step',{'state':state,'delta':delta})
        self.assertEqual(state,{'count':7})
        self.assertEqual(initial,{'count':0})

    def test_inherited_enum_input_stays_in_declaration_domain(self):
        base=module('Base', types={'n.K':{'kind':'enum','values':['X'],'open':True}},
                      functions={'n.f':func({'x':'n.K'},'Text',[ret(lit('base'))])})
        ext=module('New',['Base'],types={'n.K':{'kind':'enum_extension','values':['Y']}})
        e=engine(base,ext)
        self.assertEqual(e.run('New','n.f',{'x':'X'}),'base')
        with self.assertRaisesRegex(Execution,'input domain'): e.run('New','n.f',{'x':'Y'})

    def test_yaml_rejects_ambiguous_structure(self):
        for source in ('a: 1\na: 2','a: &x 1\nb: *x','a: !!str 1','1: value'):
            with self.assertRaises(Invalid): loads(source)
        self.assertEqual(loads('a: on\nb: 012\nc: true\nd: null'), {'a':'on','b':'012','c':True,'d':None})

    def test_schema_rejects_malformed_expression(self):
        m=module('M',functions={'n.f':func({},'Int',[ret({'op':['add','x',lit(1)]})])})
        with self.assertRaisesRegex(Invalid,'schema module'): engine(m)

if __name__ == '__main__':
    unittest.main()
