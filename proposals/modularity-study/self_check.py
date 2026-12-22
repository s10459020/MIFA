"""Bootstrap checker for the structural self-description experiment."""
import json
import re
from pathlib import Path

class Invalid(ValueError): pass
BUILTINS={'Text':str,'Bool':bool,'Int':int}

def definitions(meta):
    return {m+'::'+n:t for m,mod in meta['modules'].items()
            for n,t in mod.get('types',{}).items()}

def split_type(t):
    match=re.fullmatch(r'(Map|List)<(.+)>',t)
    return (match[1],match[2]) if match else (None,t)

def check_type(t,defs):
    container,item=split_type(t)
    if container: return check_type(item,defs)
    if item not in BUILTINS and item not in defs: raise Invalid('unknown type '+item)

def validate(value,t,defs,path='$'):
    container,item=split_type(t)
    if container=='Map':
        if type(value) is not dict: raise Invalid(path+' expected map')
        for k,v in value.items():
            if type(k) is not str: raise Invalid(path+' expected text key')
            validate(v,item,defs,path+'.'+k)
    elif container=='List':
        if type(value) is not list: raise Invalid(path+' expected list')
        for i,v in enumerate(value): validate(v,item,defs,path+f'[{i}]')
    elif item in BUILTINS:
        if type(value) is not BUILTINS[item]: raise Invalid(path+' expected '+item)
    elif item in defs:
        if type(value) is not dict: raise Invalid(path+' expected record')
        fields=defs[item]['fields']
        if set(value)-set(fields): raise Invalid(path+' unknown field')
        for name,field in fields.items():
            if name not in value:
                if not field.get('optional',False): raise Invalid(path+'.'+name+' missing')
            else: validate(value[name],field['type'],defs,path+'.'+name)
    else: raise Invalid('unknown type '+item)

def check_model(model,meta):
    defs=definitions(meta)
    validate(model,'Core::Model',defs)
    modules=model['modules']
    alltypes=definitions(model)
    def typeref(t):
        # In this experiment all type references use builtins or qualified names.
        check_type(t,alltypes)
    def contract(ref):
        try:
            m,n=ref.split('::')
            return modules[m]['contracts'][n]
        except (KeyError,ValueError) as e: raise Invalid('unknown contract '+ref) from e
    for t in alltypes.values():
        for f in t['fields'].values(): typeref(f['type'])
    for name,m in modules.items():
        for t in m.get('state',{}).values(): typeref(t)
        for c in m.get('contracts',{}).values():
            for t in c.get('state',{}).values(): typeref(t)
            for op in c['operations'].values():
                for t in [*op['inputs'].values(),op['result']]: typeref(t)
            if 'protocol' in c:
                seen=set()
                for tr in c['protocol']['transitions']:
                    key=(tr['source'],tr['operation'])
                    if key in seen or tr['operation'] not in c['operations']:
                        raise Invalid('invalid transition')
                    seen.add(key)
        expected=set()
        for port,ep in m.get('provides',{}).items():
            c=contract(ep['contract'])
            if set(ep.get('view',{})) != set(c.get('state',{})): raise Invalid('incomplete view')
            for public,local in ep.get('view',{}).items():
                if m.get('state',{}).get(local)!=c['state'][public]: raise Invalid('invalid view')
            expected.update(port+'.'+op for op in c['operations'])
        for ref in m.get('requires',{}).values(): contract(ref)
        if set(m.get('behaviors',{}))!=expected: raise Invalid('implementation mismatch')
        for behavior in m.get('behaviors',{}).values():
            steps=behavior['steps']
            if not steps or steps[-1]['kind']!='return': raise Invalid('missing return')
            for i,step in enumerate(steps):
                kind=step['kind']
                if kind=='return':
                    if i!=len(steps)-1 or 'value' not in step: raise Invalid('invalid return')
                elif kind=='set':
                    if step.get('target') not in m.get('state',{}) or 'value' not in step:
                        raise Invalid('invalid state write')
                elif kind=='call':
                    try:
                        port,op=step['target'].split('.')
                        c=contract(m['requires'][port])
                        spec=c['operations'][op]
                        if set(step.get('args',{}))!=set(spec['inputs']) or 'bind' not in step:
                            raise Invalid('invalid call arguments')
                    except (KeyError,ValueError) as e: raise Invalid('undeclared call') from e
                else: raise Invalid('unknown step')
    bound=set()
    for b in model['bindings']:
        key=(b['consumer'],b['requires'])
        if key in bound: raise Invalid('duplicate binding')
        try:
            need=modules[b['consumer']]['requires'][b['requires']]
            offer=modules[b['provider']]['provides'][b['provides']]['contract']
        except KeyError as e: raise Invalid('unknown endpoint') from e
        # Conservative structural rule. Different contracts need separate evidence.
        if need!=offer: raise Invalid('contract equivalence not established')
        bound.add(key)
    if bound!={(n,p) for n,m in modules.items() for p in m.get('requires',{})}:
        raise Invalid('unbound requirement')
    return True

def reachable_types(meta,root='Core::Model'):
    defs=definitions(meta)
    seen=set()
    def visit(t):
        _,t=split_type(t)
        if t in BUILTINS or t in seen: return
        if t not in defs: raise Invalid('unknown type '+t)
        seen.add(t)
        for f in defs[t]['fields'].values(): visit(f['type'])
    visit(root)
    return seen

def load(name):
    return json.loads(Path(__file__).with_name(name).read_text())

if __name__=='__main__':
    meta=load('self-model.json')
    print('self:',check_model(meta,meta))
    print('formation:',check_model(load('formation-model.json'),meta))
    print('reachable types:',len(reachable_types(meta)))
