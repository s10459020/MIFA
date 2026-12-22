"""Execute the single model. Host responsibilities are graph integrity and flow I/O."""
import json
from pathlib import Path
from copy import deepcopy
from kernel import Kernel,Fault
from graph import GraphFault,obj,collection,acyclic
HERE=Path(__file__).parent
class Rejected(ValueError):pass
class Unknown(Rejected):
    def __init__(self,message,state=None):
        super().__init__(message)
        self.state=deepcopy(state) if state is not None else None

class Runtime:
    def __init__(self,model=None,validate=True):
        self.model=model if model is not None else json.loads((HERE/'model.json').read_text())
        self.types=self.model['types'];self.functions=self.model['functions']
        self.modules=self.model['modules']
        self.operations={k:o for m in self.modules.values() for k,o in m['operations'].items()}
        self.relations={k:r for m in self.modules.values() for k,r in m['relations'].items()}
        self.elements={e for m in self.modules.values() for e in m['entities']}
        if validate:
            if not self.call('validate_model',self.model,fuel=100000000):raise Rejected('invalid model')
            self.check_catalog()
            from static_check import check
            check(self)
    def call(self,name,*args,fuel=30000000):
        return Kernel(self.functions,fuel).call(name,list(args))
    def check_catalog(self):
        owned_types={};owned_functions={};seen={}
        for name,m in self.modules.items():
            for group,keys,table in [('type',m['elements'],self.types),('function',m['functions'],self.functions)]:
                for k in keys:
                    if k not in table or (group,k) in seen:raise Rejected('invalid ownership '+k)
                    seen[group,k]=name
                    (owned_types if group=='type' else owned_functions)[k]=name
            for k,op in m['operations'].items():
                if op['function'] not in m['functions']:raise Rejected('unowned operation '+k)
                if op['flow'] is not None:self.check_flow(k,op['flow'])
            for p in m['parents']:
                if p not in self.modules:raise Rejected('unknown parent '+p)
        if set(owned_types)!=set(self.types) or set(owned_functions)!=set(self.functions):
            raise Rejected('unowned model definition')
        def visit(n,path):
            if n in path:raise Rejected('module cycle')
            for p in self.modules[n]['parents']:visit(p,path|{n})
        for n in self.modules:visit(n,set())
        for m in self.modules.values():
            if not set(m['entities']) <= set(m['elements']):raise Rejected('unowned entity')
            if not set(m['invariants']) <= set(m['rules']):raise Rejected('unknown invariant')
        for ref,target in self.model['references'].items():
            if ref not in self.types or target not in self.elements:raise Rejected('invalid reference declaration')
        for r in self.relations.values():
            if r['source'] not in self.elements or r['target'] not in self.elements:raise Rejected('relation endpoint')
            for side in ('source','target'):
                lo,hi=r[side+'_min'],r[side+'_max']
                if lo<0 or (hi is not None and hi<lo):raise Rejected('invalid cardinality')
        self.type_owners=owned_types;self.function_owners=owned_functions
        def ancestors(n):
            return {n}.union(*(ancestors(p) for p in self.modules[n]['parents']))
        visible={n:ancestors(n) for n in self.modules}
        def type_names(t):
            if isinstance(t,str):
                if t in self.types:yield t
            elif t['kind']=='record':
                for f in t['fields'].values():yield from type_names(f['type'])
            elif t['kind'] in ('list','map'):yield from type_names(t['item'])
            elif t['kind']=='union':
                for v in t['options']:yield from type_names(v)
        def calls(node):
            k=node['kind']
            if k=='call':yield node['name']['value']
            if k in ('call','prim'):yield from calls(node['args'])
            elif k=='arguments':
                for v in node['items']:yield from calls(v)
            elif k=='if':
                for f in ('test','then','else'):yield from calls(node[f])
            elif k=='let':
                yield from calls(node['value']);yield from calls(node['body'])
        for name,owner in owned_types.items():
            for ref in type_names(self.types[name]):
                if owned_types[ref] not in visible[owner]:raise Rejected('type dependency '+name+' → '+ref)
        for ref,target in self.model['references'].items():
            if owned_types[target] not in visible[owned_types[ref]]:raise Rejected('reference dependency '+ref)
        for name,owner in owned_functions.items():
            for ref in calls(self.functions[name]['body']):
                if owned_functions[ref] not in visible[owner]:raise Rejected('function dependency '+name+' → '+ref)
        relation_owners={r:n for n,m in self.modules.items() for r in m['relations']}
        operation_owners={o:n for n,m in self.modules.items() for o in m['operations']}
        for name,m in self.modules.items():
            for r in m['relations'].values():
                if any(owned_types[r[s]] not in visible[name] for s in ('source','target')):
                    raise Rejected('relation dependency')
            for op in m['operations'].values():
                if not op['flow']:continue
                for node in op['flow']['steps']:
                    for ref in node.get('sources',[]):
                        owner=owned_types.get(ref,relation_owners.get(ref))
                        if owner not in visible[name]:raise Rejected('flow source dependency '+ref)
                    for ref in node.get('allowed',[]):
                        if operation_owners[ref] not in visible[name]:raise Rejected('flow call dependency '+ref)
    def check_flow(self,op,flow):
        nodes={n['id']:n for n in flow['steps']}
        if len(nodes)!=len(flow['steps']) or flow['entry'] not in nodes:raise Rejected('invalid flow '+op)
        edges={}
        all_ops={k for m in self.modules.values() for k in m['operations']}
        all_defs=set(self.types)|set(self.relations)
        for ident,n in nodes.items():
            kind=n['kind'];dest=[]
            if kind not in ('read','decision','call','end'):raise Rejected('unknown flow node')
            if 'next' in n:dest.append(n['next'])
            dest+=list(n.get('branches',{}).values())
            dest += [n[k] for k in ('success','failure') if k in n]
            if kind=='end' and ('result' not in n or dest):raise Rejected('invalid end')
            if kind!='end' and not dest:raise Rejected('missing flow edge')
            if any(x not in nodes for x in dest):raise Rejected('unknown flow edge')
            if any(x not in all_ops for x in n.get('allowed',[])):raise Rejected('unknown flow call')
            if any(x not in all_defs for x in n.get('sources',[])):raise Rejected('unknown flow source')
            if any(x not in self.functions for x in n.get('compiled_conditions',{}).values()):raise Rejected('unknown condition')
            if 'selector' in n and (kind!='decision' or n['selector'] not in self.functions):raise Rejected('invalid selector')
            edges[ident]=dest
        reachable=set();todo=[flow['entry']]
        while todo:
            n=todo.pop()
            if n not in reachable:reachable.add(n);todo+=edges[n]
        if reachable!=set(nodes):raise Rejected('unreachable flow nodes '+op)
    def valid(self,value,t):
        return self.call('valid',value,t,self.types)
    def check_refs(self,value,t,g):
        if isinstance(t,str):
            if t in self.model['references']:
                if type(value) is not dict or set(value)!={'$ref'}:raise Rejected('invalid reference')
                try:o=obj(g,value)
                except GraphFault as e:raise Rejected(str(e)) from e
                if o['type']!=self.model['references'][t]:raise Rejected('reference type mismatch')
            elif t in self.types:self.check_refs(value,self.types[t],g)
        elif t['kind']=='record':
            for k,f in t['fields'].items():
                if k in value:self.check_refs(value[k],f['type'],g)
        elif t['kind']=='union':
            for option in t['options']:
                if self.valid(value,option):
                    self.check_refs(value,option,g);break
        elif t['kind']=='list':
            for x in value:self.check_refs(x,t['item'],g)
        elif t['kind']=='map':
            for x in value.values():self.check_refs(x,t['item'],g)
    def check_graph(self,g):
        if type(g) is not dict or set(g)!={'objects','links'}:raise Rejected('invalid graph')
        for ident,o in g['objects'].items():
            t=o['type']
            if t not in self.elements or not self.valid(o['attrs'],t):raise Rejected('invalid object '+ident)
            if ident!=t+':'+o['attrs']['id']:raise Rejected('invalid identity')
            self.check_refs(o['attrs'],t,g)
        for rel,pairs in g['links'].items():
            if rel not in self.relations or type(pairs) is not list:raise Rejected('unknown relation')
            r=self.relations[rel]
            if any(type(p) is not list or len(p)!=2 for p in pairs):raise Rejected('invalid pair')
            if len({tuple(p) for p in pairs})!=len(pairs):raise Rejected('duplicate link')
            for a,b in pairs:
                if a not in g['objects'] or b not in g['objects']:raise Rejected('dangling link')
                if g['objects'][a]['type']!=r['source'] or g['objects'][b]['type']!=r['target']:raise Rejected('link type')
        for rel,r in self.relations.items():
            pairs=g['links'].get(rel,[])
            for side,index,typ in [('source',1,r['target']),('target',0,r['source'])]:
                for ref in collection(g,typ):
                    count=sum(p[index]==ref['$ref'] for p in pairs)
                    lo,hi=r[side+'_min'],r[side+'_max']
                    if count<lo or hi is not None and count>hi:raise Rejected('cardinality '+rel)
        for m in self.modules.values():
            for r in m['invariants']:
                if self.call(r,g,{}, {}) is not True:raise Rejected('invariant '+r)
    def prepare(self,op,inputs,g):
        if op not in self.operations:raise Rejected('unknown operation')
        spec=self.operations[op];fields=spec['inputs']
        if type(inputs) is not dict or set(inputs)-set(fields):raise Rejected('invalid input names')
        normalized=dict(inputs)
        for k,t in fields.items():
            if k not in normalized and self.valid(None,t):normalized[k]=None
            if k not in normalized or not self.valid(normalized[k],t):raise Rejected('invalid input '+k)
            self.check_refs(normalized[k],t,g)
        return spec,normalized
    def invoke(self,op,inputs,g,*,_node=None,_parent=None):
        self.check_graph(g)
        spec,inputs=self.prepare(op,inputs,g)
        if _node is not None and op not in _node.get('allowed',[]):raise Rejected('call outside active node')
        if spec['flow_only'] and _node is None:raise Rejected('flow-only operation')
        if spec['flow'] is not None:raise Unknown('flow requires a decision driver')
        if _node is not None:
            cond=_node.get('compiled_conditions',{}).get(op)
            if cond and self.call(cond,g,inputs,{**inputs,**(_parent or {})}) is not True:raise Rejected('flow condition')
        try:out=self.call(spec['function'],g,inputs)
        except (Fault,GraphFault,KeyError,TypeError) as e:raise Rejected(str(e)) from e
        self.check_graph(out['state'])
        if not self.valid(out['result'],spec['result']):raise Rejected('invalid operation result')
        self.check_refs(out['result'],spec['result'],out['state'])
        if spec['mode']=='query' and out['state']!=g:raise Rejected('query mutated graph')
        return out['result'],out['state']
    def dispatch_entry(self,instance,operation,g):
        o=obj(g,instance)
        policies=[p for p in self.model.get('entry',[]) if p['element']==o['type']]
        if not policies:raise Rejected('no instance entry policy')
        if not any(operation in p['cases'].get(o['attrs'][p['attribute']],[]) for p in policies):
            raise Rejected('instance entry')
    def run_flow(self,op,inputs,g,driver,*,_node=None,_parent=None,budget=100):
        self.check_graph(g)
        spec,inputs=self.prepare(op,inputs,g)
        if _node is not None and op not in _node.get('allowed',[]):raise Rejected('flow outside active node')
        if spec['flow_only'] and _node is None:raise Rejected('flow-only operation')
        if _node is not None:
            c=_node.get('compiled_conditions',{}).get(op)
            if c and self.call(c,g,inputs,{**inputs,**(_parent or {})}) is not True:raise Rejected('flow condition')
        if not spec['flow']:raise Rejected('not a flow')
        if _node is None:
            for p in self.model.get('entry',[]):
                if op in [f for fs in p['cases'].values() for f in fs] and p['input'] in inputs:
                    self.dispatch_entry(inputs[p['input']],op,g)
        # Flow admission uses the same compiled operation constraints.
        try:self.call(spec['function'],g,inputs)
        except (Fault,GraphFault,KeyError,TypeError) as e:raise Rejected(str(e)) from e
        flow=spec['flow'];nodes={n['id']:n for n in flow['steps']};pos=flow['entry']
        remaining=budget if isinstance(budget,list) else [budget]
        visible=set()
        def snapshot():
            objects={k:deepcopy(v) for k,v in g['objects'].items() if v['type'] in visible}
            links={k:deepcopy(v) for k,v in g['links'].items() if k in visible}
            return {'objects':objects,'links':links}
        while remaining[0]>0:
            remaining[0]-=1
            n=nodes[pos];kind=n['kind']
            if kind=='read':visible=set(n.get('sources',[]))
            if kind=='end':
                if not self.valid(n['result'],spec['result']):raise Rejected('invalid flow result')
                return n['result'],g
            if kind=='read' and 'next' in n:pos=n['next'];continue
            if kind in ('read','decision'):
                choice=self.call(n['selector'],g,inputs) if 'selector' in n else driver(op,n,snapshot(),deepcopy(inputs))
                if choice not in n.get('branches',{}):raise Unknown('unresolved decision '+pos,g)
                pos=n['branches'][choice];continue
            if kind=='call':
                request=driver(op,n,snapshot(),deepcopy(inputs))
                if not isinstance(request,tuple) or len(request)!=2:raise Unknown('missing call evidence '+pos,g)
                sub,arguments=request
                try:
                    if sub not in n['allowed']:raise Rejected('call outside active node')
                    target,_=self.prepare(sub,arguments,g)
                    if target['flow']:
                        status,new=self.run_flow(sub,arguments,g,driver,_node=n,_parent=inputs,budget=remaining)
                        if status!='DONE':g=new;pos=n['failure'];continue
                    else:_,new=self.invoke(sub,arguments,g,_node=n,_parent=inputs)
                    g=new;pos=n['success']
                except Unknown as e:
                    if e.state is not None:g=e.state
                    pos=n['failure']
                except Rejected:pos=n['failure']
        raise Unknown('flow budget exhausted',g)
def empty_graph():return {'objects':{},'links':{}}
