"""Conservative graph access analysis in addition to the model's lexical checks."""
from runtime import Rejected
UNKNOWN=None

def check(runtime):
    m=runtime.model;fs=m['functions'];refs=m['references'];types=m['types']
    def abstract(t):
        if isinstance(t,str):
            if t in refs:return ('ref',refs[t])
            if t in types:return abstract(types[t])
            return t
        if t['kind']=='record':return ('record',{k:abstract(v['type']) for k,v in t['fields'].items()})
        if t['kind']=='list':return ('list',abstract(t['item']))
        if t['kind']=='map':return ('map',abstract(t['item']))
        return UNKNOWN
    def literal(n):
        return n[1] if isinstance(n,tuple) and n[0]=='literal' else None
    visited=set()
    relation_owners={r:n for n,mod in runtime.modules.items() for r in mod['relations']}
    def check_value(value,field,owner):
        if isinstance(value,tuple) and value[0]=='literal':
            if not runtime.valid(value[1],field):raise Rejected('invalid literal in '+owner)
    def writable(entity,owner):
        if runtime.type_owners[entity]!=runtime.function_owners[owner]:
            raise Rejected('foreign mutation '+entity+' in '+owner)
    def run(name,values):
        signature=(name,repr(values))
        if signature in visited:return UNKNOWN
        visited.add(signature)
        f=fs[name]
        return walk(f['body'],dict(zip(f['params'],values)),name)
    def walk(n,env,owner):
        k=n['kind']
        if k=='lit':return ('literal',n['value'])
        if k=='var':return env.get(n['name'])
        if k=='let':
            val=walk(n['value'],env,owner)
            return walk(n['body'],{**env,n['name']:val},owner)
        if k=='if':
            walk(n['test'],env,owner)
            a=walk(n['then'],env,owner);b=walk(n['else'],env,owner)
            return a if a==b else (b if a is None else a if b is None else None)
        if k=='arguments':return ('args',[walk(x,env,owner) for x in n['items']])
        if k not in ('call','prim'):raise Rejected('unknown expression '+owner)
        name=n['name'].get('value')
        av=walk(n['args'],env,owner)
        args=av[1] if av and av[0]=='args' else []
        if k=='call':
            if name not in fs:raise Rejected('unknown function '+str(name))
            # Core functions are checked by validate_model.
            if runtime.function_owners.get(name)=='Core':return UNKNOWN
            return run(name,args)
        if name=='get' and len(args)==2:
            key=literal(args[1]);base=args[0]
            if isinstance(base,tuple) and base[0]=='record':return base[1].get(key)
            return UNKNOWN
        if name=='put' and len(args)==3:
            base,key,val=args;key=literal(key)
            if isinstance(base,tuple) and base[0]=='record':return ('record',{**base[1],key:val})
            if base==('literal',{}):
                if key=='$ref' and isinstance(val,tuple) and val[0]=='refkey':return ('ref',val[1])
                return ('record',{key:val})
            return UNKNOWN
        if name in ('graph_get','graph_set'):
            target=args[1];field=literal(args[2])
            if not isinstance(field,str):raise Rejected('dynamic graph field '+owner)
            if isinstance(target,tuple) and target[0]=='ref':
                entity=target[1];fields=types[entity]['fields']
                if field not in fields:raise Rejected('unknown field '+entity+'.'+field+' in '+owner)
                if name=='graph_set':
                    writable(entity,owner)
                    if field=='id':raise Rejected('identity mutation '+owner)
                    check_value(args[3],fields[field]['type'],owner)
                if name=='graph_get':return abstract(fields[field]['type'])
            elif name=='graph_get' or name=='graph_set':
                raise Rejected('unresolved graph target '+owner)
            return 'Graph' if name=='graph_set' else UNKNOWN
        if name in ('graph_neighbors','graph_incoming'):
            rel=literal(args[1])
            if rel not in runtime.relations:raise Rejected('unknown relation '+str(rel))
            side='target' if name=='graph_neighbors' else 'source'
            return ('list',('ref',runtime.relations[rel][side]))
        if name=='graph_collection':return ('list',('ref',literal(args[1])))
        if name=='graph_create':
            entity=literal(args[1])
            if entity not in runtime.elements:raise Rejected('unknown entity '+str(entity))
            writable(entity,owner)
            attrs=args[2]
            if isinstance(attrs,tuple) and attrs[0]=='record':
                fields=types[entity]['fields'];actual=attrs[1]
                if set(actual)-set(fields):raise Rejected('unknown created field '+owner)
                if any(k not in actual and not f['optional'] for k,f in fields.items()):
                    raise Rejected('missing created field '+owner)
                for k,v in actual.items():check_value(v,fields[k]['type'],owner)
            return 'Graph'
        if name=='graph_delete':
            target=args[1]
            if isinstance(target,tuple) and target[0]=='ref':writable(target[1],owner)
            else:raise Rejected('unresolved deletion target '+owner)
            return 'Graph'
        if name in ('graph_link','graph_unlink','graph_acyclic'):
            rel=literal(args[1])
            if rel not in runtime.relations:raise Rejected('unknown relation '+str(rel))
            if name!='graph_acyclic':
                if relation_owners[rel]!=runtime.function_owners[owner]:raise Rejected('foreign relation mutation '+owner)
                for value,side in zip(args[2:],('source','target')):
                    if isinstance(value,tuple) and value[0]=='ref' and value[1]!=runtime.relations[rel][side]:
                        raise Rejected('relation endpoint type '+owner)
        if name=='ref_key':return ('refkey',literal(args[0]))
        if name=='head' and isinstance(args[0],tuple) and args[0][0]=='list':return args[0][1]
        if name=='tail' and isinstance(args[0],tuple) and args[0][0]=='list':return args[0]
        return UNKNOWN
    def mutates(name,path):
        if name in path:return False
        def scan(n):
            k=n['kind']
            if k=='prim' and n['name'].get('value') in ('graph_create','graph_set','graph_delete','graph_link','graph_unlink'):
                return True
            if k=='call' and mutates(n['name']['value'],path|{name}):return True
            if k in ('call','prim'):return scan(n['args'])
            if k=='arguments':return any(scan(x) for x in n['items'])
            if k=='if':return any(scan(n[x]) for x in ('test','then','else'))
            if k=='let':return scan(n['value']) or scan(n['body'])
            return False
        return scan(fs[name]['body'])
    # Resolve known operation input shapes and visit their complete expressions.
    for op,spec in runtime.operations.items():
        function=spec['function']
        if runtime.function_owners.get(function)=='Core':continue
        if spec['mode']=='query' and mutates(function,set()):raise Rejected('query mutation '+op)
        inputs=('record',{k:abstract(t) for k,t in spec['inputs'].items()})
        run(function,['Graph',inputs])
        if spec['flow']:
            for node in spec['flow']['steps']:
                if 'selector' in node:run(node['selector'],['Graph',inputs])
                for child,fn in node.get('compiled_conditions',{}).items():
                    child_fields={k:abstract(t) for k,t in runtime.operations[child]['inputs'].items()}
                    parent_fields={k:abstract(t) for k,t in spec['inputs'].items()}
                    run(fn,['Graph',('record',child_fields),('record',{**child_fields,**parent_fields})])
    return True
