"""Bootstrap for a pure expression language. Host primitives are explicit."""
from collections import Counter

class Fault(ValueError): pass

def equal(a,b):
    if type(a) is not type(b): return False
    if type(a) is list: return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
    if type(a) is dict: return a.keys()==b.keys() and all(equal(a[k],b[k]) for k in a)
    return a==b

def primitive(name, a):
    def arity(n):
        if len(a)!=n: raise Fault('primitive arity: '+name)
    if name=='get':
        arity(2)
        if type(a[0]) is not dict or a[1] not in a[0]: raise Fault('missing key: '+str(a[1]))
        return a[0][a[1]]
    if name=='put':
        arity(3)
        if type(a[0]) is not dict or type(a[1]) is not str: raise Fault('map required')
        return {**a[0],a[1]:a[2]}
    if name=='kind':
        arity(1)
        kinds={str:'text',int:'int',bool:'bool',list:'list',dict:'map',type(None):'null'}
        if type(a[0]) not in kinds: raise Fault('unsupported value')
        return kinds[type(a[0])]
    if name=='keys':
        arity(1)
        if type(a[0]) is not dict: raise Fault('map required')
        return list(a[0])
    if name=='empty':
        arity(1)
        if type(a[0]) not in (list,dict): raise Fault('collection required')
        return not a[0]
    if name in ('head','tail'):
        arity(1)
        if type(a[0]) is not list or not a[0]: raise Fault('nonempty list required')
        return a[0][0] if name=='head' else a[0][1:]
    if name=='cons':
        arity(2)
        if type(a[1]) is not list: raise Fault('list required')
        return [a[0],*a[1]]
    if name=='eq':
        arity(2)
        return equal(a[0],a[1])
    if name in ('sub','lt'):
        arity(2)
        if any(type(x) is not int for x in a): raise Fault('integer required')
        return {'sub':lambda:a[0]-a[1], 'lt':lambda:a[0]<a[1]}[name]()
    if name=='fail':
        arity(1)
        raise Fault(str(a[0]))
    raise Fault('unknown primitive: '+str(name))

class Kernel:
    def __init__(self,definitions,fuel=2000000):
        self.definitions=definitions
        self.fuel=fuel
        self.used=Counter()
    def evaluate(self,node,env):
        self.fuel-=1
        if self.fuel<0: raise Fault('evaluation budget exhausted')
        if type(node) is not dict or 'kind' not in node: raise Fault('invalid node')
        k=node['kind']
        if k=='lit': return node['value']
        if k=='arguments': return [self.evaluate(x,env) for x in node['items']]
        if k=='let':
            value=self.evaluate(node['value'],env)
            return self.evaluate(node['body'],{**env,node['name']:value})
        if k=='var':
            if node['name'] not in env: raise Fault('unbound variable')
            return env[node['name']]
        if k=='if':
            test=self.evaluate(node['test'],env)
            if type(test) is not bool: raise Fault('boolean required')
            return self.evaluate(node['then'] if test else node['else'],env)
        if k in ('call','prim'):
            name=self.evaluate(node['name'],env)
            args=self.evaluate(node['args'],env)
            if type(name) is not str or type(args) is not list: raise Fault('invalid invocation')
            if k=='prim':
                self.used[name]+=1
                return primitive(name,args)
            if name not in self.definitions: raise Fault('unknown function: '+name)
            f=self.definitions[name]
            if len(set(f['params']))!=len(f['params']): raise Fault('duplicate parameter')
            if len(args)!=len(f['params']): raise Fault('function arity: '+name)
            return self.evaluate(f['body'],dict(zip(f['params'],args)))
        raise Fault('unknown node: '+str(k))
    def call(self,name,args):
        return self.evaluate({'kind':'call','name':{'kind':'lit','value':name},
                              'args':{'kind':'lit','value':args}}, {})
