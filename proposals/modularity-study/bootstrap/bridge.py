"""Translate the structural research fixture into the pure semantic language.
Only finite Int profiles and the listed expression forms are supported.
"""
import ast
import json
from pathlib import Path

def lit(x): return {'kind':'lit','value':x}
def var(x): return {'kind':'var','name':x}
def args(*xs): return {'kind':'arguments','items':list(xs)}
def prim(n,*xs): return {'kind':'prim','name':lit(n),'args':args(*xs)}
def call(n,*xs): return {'kind':'call','name':lit(n),'args':args(*xs)}
def get(x,k): return prim('get',x,lit(k))
def cond(t,a,b): return {'kind':'if','test':t,'then':a,'else':b}
def conjunction(xs):
    out=lit(True)
    for x in reversed(xs): out=cond(x,out,lit(False))
    return out
def mapping(items):
    out=lit({})
    for k,v in items.items(): out=prim('put',out,lit(k),v)
    return out
def function(params,body): return {'params':params,'body':body}

def expression(text):
    def visit(n):
        if isinstance(n,ast.Constant) and type(n.value) in (int,bool): return lit(n.value)
        if isinstance(n,ast.Name):
            for prefix,scope in [('before_','before'),('after_','after'),('arg_','args'),
                                 ('local_','local'),('var_','vars')]:
                if n.id.startswith(prefix): return get(var(scope),n.id[len(prefix):])
            if n.id=='result': return var('result')
        if isinstance(n,ast.BinOp) and isinstance(n.op,ast.Sub): return prim('sub',visit(n.left),visit(n.right))
        if isinstance(n,ast.BoolOp) and isinstance(n.op,ast.And): return conjunction([visit(x) for x in n.values])
        if isinstance(n,ast.Compare) and len(n.ops)==1:
            a,b=visit(n.left),visit(n.comparators[0]); op=n.ops[0]
            if isinstance(op,ast.Eq): return prim('eq',a,b)
            if isinstance(op,ast.Lt): return prim('lt',a,b)
            if isinstance(op,ast.Gt): return prim('lt',b,a)
            if isinstance(op,ast.GtE): return cond(prim('lt',a,b),lit(False),lit(True))
            if isinstance(op,ast.LtE): return cond(prim('lt',b,a),lit(False),lit(True))
        raise ValueError('unsupported expression: '+ast.dump(n))
    return visit(ast.parse(text,mode='eval').body)

def translate(source,profile,definitions):
    defs=dict(definitions)
    contracts={}
    modules={}
    bindings={name:{} for name in source['modules']}
    def domain(t):
        if t not in profile['domains']: raise ValueError('missing domain '+t)
        return profile['domains'][t]
    for m,mod in source['modules'].items():
        for n,c in mod.get('contracts',{}).items():
            ref=m+'::'+n
            operations={}
            for op,spec in c['operations'].items():
                prefix=ref+'.'+op
                checks=[]
                for name,t in spec['inputs'].items():
                    checks.append(call('contains',lit(domain(t)),get(var('args'),name)))
                # Require exactly the declared input names.
                checks.extend([call('subset',prim('keys',var('args')),lit(list(spec['inputs']))),
                               call('subset',lit(list(spec['inputs'])),prim('keys',var('args')))])
                for name,t in c.get('state',{}).items():
                    checks.append(call('contains',lit(domain(t)),get(var('before'),name)))
                pre=conjunction([*checks,expression(spec.get('pre','True'))])
                post=conjunction([call('contains',lit(domain(spec['result'])),var('result')),
                    *(call('contains',lit(domain(t)),get(var('after'),name))
                      for name,t in c.get('state',{}).items()),expression(spec.get('post','True'))])
                defs[prefix+'.pre']=function(['before','args'],pre)
                defs[prefix+'.post']=function(['before','args','after','result'],post)
                operations[op]={'pre':prefix+'.pre','post':prefix+'.post'}
            transitions={}
            if 'protocol' in c:
                initial=c['protocol']['initial']
                for t in c['protocol']['transitions']:
                    transitions.setdefault(t['source'],{})[t['operation']]=t['target']
            else:
                transitions={'ready':{op:'ready' for op in operations}}
            contracts[ref]={'operations':operations,'transitions':transitions,
                            'initial':c.get('protocol',{}).get('initial','ready')}
        bodies={}
        for name,body in mod.get('behaviors',{}).items():
            port,op=name.split('.')
            steps=[]
            for step in body['steps']:
                kind=step['kind']
                if kind=='set': steps.append({'kind':kind,'target':step['target'],'value':expression(step['value'])})
                elif kind=='return': steps.append({'kind':kind,'value':expression(step['value'])})
                elif kind=='call':
                    target,operation=step['target'].split('.')
                    steps.append({'kind':kind,'port':target,'operation':operation,'bind':step['bind'],
                                  'args':mapping({k:expression(v) for k,v in step.get('args',{}).items()})})
                else: raise ValueError('unknown step')
            bodies.setdefault(port,{})[op]=steps
        modules[m]={'provides':{p:{'contract':e['contract'],'view':e.get('view',{})}
                                for p,e in mod.get('provides',{}).items()},
                    'requires':mod.get('requires',{}),'bodies':bodies}
    for b in source['bindings']:
        bindings[b['consumer']][b['requires']]={'module':b['provider'],'port':b['provides']}
    state={'data':profile['initial'],'sessions':{}}
    for m,mod in source['modules'].items():
        state['sessions'][m]={}
        for port,ep in mod.get('provides',{}).items():
            cm,cn=ep['contract'].split('::')
            c=source['modules'][cm]['contracts'][cn]
            state['sessions'][m][port]=c.get('protocol',{}).get('initial','ready')
    return {'contracts':contracts,'modules':modules,'bindings':bindings},state,defs

def load_formation(definitions):
    from self_check import load,check_model
    from .kernel import Kernel
    model=load('formation-model.json')
    meta=load('self-model.json')
    if not Kernel(definitions,20000000).call('validate_source',[model,meta,definitions]):
        raise ValueError('invalid source structure')
    # Independent reference check for comparison with the semantic model.
    check_model(model,meta)
    return translate(model,load('execution-profile.json'),definitions)

def structural_schema(meta):
    from self_check import definitions, split_type, BUILTINS
    def descriptor(t):
        container,item=split_type(t)
        if container: return {'kind':container.lower(),'item':descriptor(item)}
        if item in BUILTINS: return {'kind':'primitive','name':{'Text':'text','Bool':'bool','Int':'int'}[item]}
        return {'kind':'ref','name':item}
    return {name:{field:{'type':descriptor(spec['type']),'optional':spec.get('optional',False)}
                  for field,spec in typ['fields'].items()}
            for name,typ in definitions(meta).items()}

def check_structure(value,meta,definitions,interpreted=False):
    from .kernel import Kernel
    types=structural_schema(meta)
    desc={'kind':'ref','name':'Core::Model'}
    args=[desc,value,types,definitions]
    kernel=Kernel(definitions,20000000)
    if interpreted:
        params=dict(zip(definitions['valid_value']['params'],args))
        return kernel.call('eval',[definitions['valid_value']['body'],params,definitions])
    return kernel.call('valid_value',args)
