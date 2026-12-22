"""Convert the checked-in source snapshot to a single executable model."""
import json,re
from pathlib import Path
from ast_tools import *
from source_loader import modules
HERE=Path(__file__).parent
SRC=HERE/'source'
model=json.loads((HERE/'l1.json').read_text())
types,functions=model['types'],model['functions']
model['modules']={}
types['ID']={"kind":"nonempty"}
types['PositiveInt']={"kind":"int_min","minimum":1}
types['NumberOrNull']={"kind":"union","options":["Int","Float","Null"]}
types['TextOrNull']={"kind":"union","options":["Text","Null"]}
model['primitives']['graph_incoming']={"parameters":["Graph","Text","Ref"],"result":"List"}
def rec(fields):return {"kind":"record","fields":{k:{"type":v,"optional":False} for k,v in fields.items()}}
def typ(t):
    if isinstance(t,str):return {"Text":"Text","Bool":"Bool","ID":"ID","PositiveInt":"PositiveInt"}.get(t,t)
    if 'ref' in t:return 'Ref_'+t['ref']
    if 'optional' in t:return {"kind":"union","options":[typ(t['optional']),"Null"]}
    if 'enum' in t:return {"kind":"enum","values":t['enum']}
    raise ValueError(t)
def mapping(fields):
    out=L({})
    for k,v in fields.items():out=P('put',out,L(k),v)
    return out
sources=modules()
rules=[];ops={};relations={};elements={}; owners={}
for m in sources:
    for e in m['definition']['elements']:
        ident=e['id'];elements[ident]=e
        types[ident]=rec({k:typ(v) for k,v in e['attrs'].items()})
        types['Ref_'+ident]=rec({'$ref':'Text'})
    for r in m['definition']['relations']:relations[r['id']]=r
    for o in m['function']['operations']:ops[o['id']]=o
    rules+=m['constraint']['rules']
g,inp,bindings,item=V('graph'),V('input'),V('bindings'),V('item')
counter=0
def value(x,local=None):
    global counter
    local=local or {}
    if isinstance(x,str) and x.startswith('$'):
        path=x[1:].split('.'); root=path[0]
        if root=='input':out=inp
        elif root=='item':out=item
        elif root in local:out=local[root]
        else:raise ValueError('unbound '+x)
        if len(path)>2:raise ValueError(x)
        if len(path)==2:
            out=G(out,path[1]) if root=='input' else P('graph_get',g,out,L(path[1]))
        return out
    if not isinstance(x,dict):return L(x)
    if len(x)!=1:raise ValueError(x)
    k,v=next(iter(x.items()))
    if k in ('eq','ne','gte','and','or'):
        xs=[value(z,local) for z in v]
        if k=='eq':return P('eq',*xs)
        if k=='ne':return I(P('eq',*xs),L(False),L(True))
        if k=='gte':return I(P('lt',*xs),L(False),L(True))
        out=L(k=='and')
        for z in reversed(xs):out=I(z,out,L(False)) if k=='and' else I(z,L(True),out)
        return out
    if k=='nonblank':return P(k,value(v,local))
    if k=='size':return P('graph_count',g,L(v))
    if k in ('unique','acyclic'):return P('graph_'+k,g,L(v))
    if k=='incoming_count':return P('size',P('graph_incoming',g,L(v['relation']),value(v['to'],local)))
    if k=='merge':return P('merge',value(v['existing'],local),value(v['incoming'],local))
    if k=='percent':return P('percent',value(v['part'],local),value(v['total'],local))
    if k in ('all','sum'):
        counter+=1;n='Q'+str(counter)
        pred=value(v.get('where',True),local)
        val=L(True) if k=='all' else P('graph_get',g,item,L(v['attribute']))
        tail=C(n,P('tail',V('items')),g,inp,bindings)
        if k=='all':body=I(pred,tail,L(False))
        else:
            # Addition expressed using subtraction.
            add=lambda a,b:P('sub',a,P('sub',L(0),b))
            body=I(pred,add(val,tail),tail)
        body=B('item',P('head',V('items')),body)
        functions[n]=F(['items','graph','input','bindings'],
          I(P('empty',V('items')),L(k=='all' if k=='all' else 0),body))
        return C(n,P('graph_neighbors',g,L(v['relation']),value(v['from'],local)),g,inp,bindings)
    raise ValueError('unsupported '+k)
# Bind source names to input references. Created bindings are local to the operation.
for r in rules:
    previous=set(functions)
    local={k:G(inp,k) for k in ops.get(r.get('operation'),{}).get('inputs',{})}
    functions[r['id']]=F(['graph','input','bindings'],value(r['require'],local))
    owner=next(m['module'] for m in sources if r in m['constraint']['rules'])
    for n in set(functions)-previous:owners[n]=owner
for m in sources:
    catalog={"parents":m['parents'],"operations":{},"elements":[e['id'] for e in m['definition']['elements']],
             "relations":{},"rules":[r['id'] for r in m['constraint']['rules']]}
    for r in m['definition']['relations']:
        def card(s):
            a,b=s.split('..');return int(a),None if b=='*' else int(b)
        lo,hi=card(r['from_card']);tl,th=card(r['to_card'])
        # Source cardinality counts incoming links per target.
        catalog['relations'][r['id']]={"source":r['from'],"target":r['to'],
          "source_min":lo,"source_max":hi,"target_min":tl,"target_max":th}
    for o in m['function']['operations']:
        previous=set(functions)
        local={k:G(inp,k) for k in o['inputs']}
        applicable=[r['id'] for r in rules if r.get('operation')==o['id']]
        checks=[C(r,g,inp,L({})) for r in applicable]
        result=value(o['return'],local) if 'return' in o and 'collection' not in o['return'] else (
            P('graph_collection',g,L(o['return']['collection'])) if 'return' in o else L(None))
        final=mapping({'state':g,'result':result})
        # Compile effects in order with fresh graph and binding environments.
        def effects(i,local):
            if i==len(o.get('effects',[])):return final
            effect=o['effects'][i];kind,data=next(iter(effect.items()))
            if kind=='create':
                attrs={k:value(v,local) for k,v in data['attrs'].items()}
                ng=P('graph_create',g,L(data['type']),mapping(attrs))
                # Identity is derived from the created id expression.
                ref=mapping({'$ref':P('ref_key',L(data['type']),attrs['id'])})
                local={**local,data['as']:ref}
            elif kind=='set':
                path,new=data;root,field=path[1:].split('.')
                ng=P('graph_set',g,local[root],L(field),value(new,local))
            elif kind in ('link','unlink'):
                rel,a,b=data;ng=P('graph_'+kind,g,L(rel),value(a,local),value(b,local))
            elif kind=='delete':ng=P('graph_delete',g,value(data,local))
            else:raise ValueError(kind)
            return B('graph',ng,effects(i+1,local))
        final_body=effects(0,local)
        for check in reversed(checks):final_body=I(check,final_body,P('fail',L('admission '+o['id'])))
        functions[o['id']]=F(['graph','input'],B('bindings',L({}),final_body))
        flow=o.get('flow')
        if flow:
            flow=json.loads(json.dumps(flow))
            for node in flow['steps']:
                if o['id']=='F024' and node.get('name')=='type':
                    selector='S'+o['id']+'_'+node['id']
                    functions[selector]=F(['graph','input'],P('graph_get',g,G(inp,'t'),L('type')))
                    node['selector']=selector
                if 'conditions' in node:
                    node['compiled_conditions']={}
                    for fid,condition in node.pop('conditions').items():
                        # Flow conditions refer to the parent input and its bound instance.
                        parent={k:G(bindings,k) for k in set(o['inputs']) | set(ops[fid]['inputs'])}
                        # Callee arguments are supplied under input; the task binding remains local.
                        q='FC'+o['id']+'_'+node['id']+'_'+fid
                        functions[q]=F(['graph','input','bindings'],value(condition,parent))
                        node['compiled_conditions'][fid]=q
        if flow:
            result_type={"kind":"enum","values":sorted({n['result'] for n in flow['steps'] if n['kind']=='end'})}
        elif 'return' in o:
            if 'collection' in o['return']:result_type={"kind":"list","item":"Ref_"+o['return']['collection']}
            else:result_type='NumberOrNull'
        else:result_type='Null'
        catalog['operations'][o['id']]={"name":o['name'],"description":o.get('description',''),
          "inputs":{k:typ(v) for k,v in o['inputs'].items()},"result":result_type,
          "mode":"flow" if flow else "query" if 'return' in o else "command","function":o['id'],
          "flow":flow,"flow_only":o.get('flow_only',False)}
        for n in set(functions)-previous:owners[n]=m['module']
    model['modules'][m['module']]=catalog
model['primitives']['ref_key']={"parameters":["Text","Text"],"result":"Text"}
# Declare ownership once for every type and function.
model['types']['Model']['fields']['modules']['optional']=False
model['types']['Model']['fields']['references']={"type":{"kind":"map","item":"Text"},"optional":False}
model['references']={'Ref_'+e:e for e in elements}
model['types']['Module']['fields']['procedures']={"type":{"kind":"map","item":"Procedure"},"optional":False}
model['types']['Module']['fields']['labels']={"type":{"kind":"map","item":"Text"},"optional":False}
for field in ('functions','entities','invariants'):
    model['types']['Module']['fields'][field]={"type":{"kind":"list","item":"Text"},"optional":False}
# ownership and graph integrity metadata
# model['types']['Module']['fields']['functions']={"type":{"kind":"list","item":"Text"},"optional":False}
core_types=[n for n in types if n not in elements and not n.startswith('Ref_D')]
core_functions=[n for n in functions if n not in owners]
model['modules']['Core']={"parents":[],"elements":core_types,"relations":{},"rules":[],"functions":core_functions,"entities":[],"invariants":[],"labels":{},"procedures":{},
 "operations":{n:{"name":n,"description":"", "inputs":{p:"Any" for p in functions[n]["params"]},
                  "result":"Bool" if n=="validate_model" else "Any","mode":"function",
                  "function":n,"flow":None,"flow_only":False} for n in ("validate_model","eval")}}
for name,cat in model['modules'].items():
    if name=='Core':continue
    cat['procedures']=next(m for m in sources if m['module']==name).get('task_types',{})
    cat['entities']=list(cat['elements'])
    cat['labels']={e:elements[e]['name'] for e in cat['entities']}
    cat['invariants']=[r['id'] for m in sources if m['module']==name for r in m['constraint']['rules'] if r.get('scope')=='all']
    cat['parents']=['Core',*cat['parents']]
    cat['elements'] += ['Ref_'+e for e in cat['elements']]
    cat['functions']=[n for n in functions if owners.get(n)==name]
# Retain the original entry policy as structured metadata.
model['entry']=sources[[m['module'] for m in sources].index('Plan')]['function']['entry']
# Declare entry in the self-description.
l1=json.loads((HERE/'l1.json').read_text())

(HERE/'model.json').write_text(json.dumps(model,ensure_ascii=False,separators=(',',':'))+'\n')
