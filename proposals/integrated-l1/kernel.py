"""Bootstrap for a pure expression language. Host primitives are explicit."""
from collections import Counter
from graph import GRAPH_PRIMITIVES

class Fault(ValueError): pass

def equal(a,b):
    if type(a) is not type(b): return False
    if type(a) is list: return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
    if type(a) is dict: return a.keys()==b.keys() and all(equal(a[k],b[k]) for k in a)
    return a==b

def primitive(name, a):
    def arity(n):
        if len(a)!=n: raise Fault('primitive arity: '+name)
    if name=='apply_primitive':
        arity(2)
        if a[0]=='apply_primitive': return primitive(a[1][0],a[1][1])
        return primitive(a[0],a[1])
    if name=='size':
        arity(1)
        if type(a[0]) not in (list,dict,str): raise Fault('collection required')
        return len(a[0])
    if name=='nonblank':
        arity(1)
        if type(a[0]) is not str: raise Fault('text required')
        return bool(a[0].strip())
    if name in GRAPH_PRIMITIVES:
        return GRAPH_PRIMITIVES[name](*a)
    if name=='get':
        arity(2)
        if type(a[0]) is not dict or a[1] not in a[0]: raise Fault('missing key: '+str(a[1]))
        return a[0][a[1]]
    if name=='put':
        arity(3)
        if type(a[0]) is not dict or type(a[1]) is not str: raise Fault('map required')
        return {**a[0],a[1]:a[2]}
    if name=='chars':
        arity(1)
        if type(a[0]) is not str: raise Fault('text required')
        return list(a[0])
    if name=='join':
        arity(1)
        if type(a[0]) is not list or any(type(x) is not str for x in a[0]): raise Fault('text list required')
        return ''.join(a[0])
    if name=='kind':
        arity(1)
        kinds={str:'text',int:'int',float:'float',bool:'bool',list:'list',dict:'map',type(None):'null'}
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
        # Explicit continuations keep model recursion independent of Python's stack.
        done=object()
        stack=[]
        value=None
        while True:
            if node is not done:
                self.fuel-=1
                if self.fuel<0: raise Fault('evaluation budget exhausted')
                if type(node) is not dict or 'kind' not in node: raise Fault('invalid node')
                k=node['kind']
                if k=='lit':
                    value=node['value']; node=done
                elif k=='var':
                    if node['name'] not in env: raise Fault('unbound variable')
                    value=env[node['name']]; node=done
                elif k=='let':
                    stack.append(('let',node['name'],node['body'],env))
                    node=node['value']
                elif k=='if':
                    stack.append(('if',node['then'],node['else'],env))
                    node=node['test']
                elif k=='arguments':
                    items=node['items']
                    if items:
                        stack.append(('items',items,1,[],env)); node=items[0]
                    else: value=[]; node=done
                elif k in ('call','prim'):
                    stack.append(('name',k,node['args'],env)); node=node['name']
                else: raise Fault('unknown node: '+str(k))
                continue
            if not stack: return value
            frame=stack.pop()
            tag=frame[0]
            if tag=='let':
                _,name,body,scope=frame
                node,env=body,{**scope,name:value}
            elif tag=='if':
                _,yes,no,scope=frame
                if type(value) is not bool: raise Fault('boolean required')
                node,env=(yes if value else no),scope
            elif tag=='items':
                _,items,index,values,scope=frame
                values.append(value)
                if index<len(items):
                    stack.append(('items',items,index+1,values,scope))
                    node,env=items[index],scope
                else: value=values
            elif tag=='name':
                _,kind,arguments,scope=frame
                stack.append(('apply',kind,value))
                node,env=arguments,scope
            elif tag=='apply':
                _,kind,name=frame
                if type(name) is not str or type(value) is not list: raise Fault('invalid invocation')
                if kind=='prim':
                    self.used[name]+=1
                    value=primitive(name,value)
                else:
                    if name not in self.definitions: raise Fault('unknown function: '+name)
                    f=self.definitions[name]
                    if len(set(f['params']))!=len(f['params']): raise Fault('duplicate parameter')
                    if len(value)!=len(f['params']): raise Fault('function arity: '+name)
                    node,env=f['body'],dict(zip(f['params'],value))
    def call(self,name,args):
        return self.evaluate({'kind':'call','name':{'kind':'lit','value':name},
                              'args':{'kind':'lit','value':args}}, {})
