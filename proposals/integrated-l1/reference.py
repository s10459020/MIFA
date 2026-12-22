"""Independent interpreter for the frozen legacy snapshot, for migration comparison."""
import json
from pathlib import Path
from copy import deepcopy
from source_loader import modules
class LegacyError(ValueError):pass
class Legacy:
    def __init__(self):
        mods=modules()
        self.ops={o['id']:o for m in mods for o in m['function']['operations']}
        self.rules=[r for m in mods for r in m['constraint']['rules']]
    def eval(self,x,g,inputs,bindings):
        if isinstance(x,str) and x.startswith('$'):
            parts=x[1:].split('.');root=parts[0]
            v=inputs if root=='input' else bindings[root]
            if len(parts)==2:
                if root=='input':return v.get(parts[1])
                return g['objects'][v['$ref']]['attrs'][parts[1]]
            return v
        if not isinstance(x,dict):return x
        op,v=next(iter(x.items()))
        ev=lambda a:self.eval(a,g,inputs,bindings)
        if op=='eq':return ev(v[0])==ev(v[1])
        if op=='ne':return ev(v[0])!=ev(v[1])
        if op=='and':return all(ev(a) for a in v)
        if op=='or':return any(ev(a) for a in v)
        if op=='gte':return ev(v[0])>=ev(v[1])
        if op=='nonblank':return isinstance(ev(v),str) and bool(ev(v).strip())
        if op=='size':return sum(o['type']==v for o in g['objects'].values())
        if op=='acyclic':
            edges=g['links'].get(v,[])
            def visit(n,path):return n not in path and all(visit(b,path|{n}) for a,b in edges if a==n)
            return all(visit(a,set()) for a,b in edges)
        if op=='unique':
            ids=[o['attrs']['id'] for o in g['objects'].values() if o['type']==v]
            return len(ids)==len(set(ids))
        if op=='incoming_count':
            target=ev(v['to'])['$ref']
            return sum(b==target for a,b in g['links'].get(v['relation'],[]))
        if op in ('all','sum'):
            start=ev(v['from'])['$ref'];out=[]
            for a,b in g['links'].get(v['relation'],[]):
                if a!=start:continue
                scope={**bindings,'item':{'$ref':b}}
                if self.eval(v.get('where',True),g,inputs,scope):
                    out.append(g['objects'][b]['attrs'][v['attribute']] if op=='sum' else True)
            return all(out) if op=='all' else sum(out)
        if op=='percent':
            a,b=ev(v['part']),ev(v['total'])
            return 100*a/b if b else None
        if op=='merge':
            a,b=ev(v['existing']),ev(v['incoming'])
            if a is None:
                if b is not None and type(json.loads(b)) is not dict:raise LegacyError('note')
                return b
            if b is None:
                if type(json.loads(a)) is not dict:raise LegacyError('note')
                return a
            x,y=json.loads(a),json.loads(b)
            for k,z in y.items():
                if k=='sections' and k in x:
                    for s in z:
                        matches=[p for p in x[k] if p['id']==s['id']]
                        if matches and matches[0]!=s:raise LegacyError('conflict')
                        if not matches:x[k].append(s)
                elif k in x and x[k]!=z:raise LegacyError('conflict')
                else:x[k]=z
            return json.dumps(x,ensure_ascii=False,separators=(',',':'))
        raise LegacyError(op)
    def run(self,op,inputs,graph):
        g=deepcopy(graph);o=self.ops[op];b={}
        # Legacy input references are bound under their declared parameter names.
        b.update({k:v for k,v in inputs.items() if isinstance(v,dict) and '$ref' in v})
        for r in self.rules:
            if r.get('operation')==op and not self.eval(r['require'],g,inputs,b):raise LegacyError(r['id'])
        ev=lambda x:self.eval(x,g,inputs,b)
        for effect in o.get('effects',[]):
            kind,v=next(iter(effect.items()))
            if kind=='create':
                attrs={k:ev(x) for k,x in v['attrs'].items()}
                key=v['type']+':'+attrs['id']
                if key in g['objects']:raise LegacyError('duplicate')
                g['objects'][key]={'type':v['type'],'attrs':attrs};b[v['as']]={'$ref':key}
            elif kind=='set':
                path,val=v;root,field=path[1:].split('.')
                target=b[root]['$ref'];g['objects'][target]['attrs'][field]=ev(val)
            elif kind in ('link','unlink'):
                rel,a,z=v;pair=[ev(a)['$ref'],ev(z)['$ref']]
                pairs=g['links'].setdefault(rel,[])
                if kind=='link':
                    if pair in pairs:raise LegacyError('duplicate link')
                    pairs.append(pair)
                else:
                    if pair not in pairs:raise LegacyError('missing link')
                    pairs.remove(pair)
            elif kind=='delete':
                target=ev(v)['$ref'];del g['objects'][target]
                for r,pairs in g['links'].items():g['links'][r]=[p for p in pairs if target not in p]
            else:raise LegacyError(kind)
        result=o.get('return')
        if isinstance(result,dict) and 'collection' in result:
            result=[{'$ref':k} for k,v in g['objects'].items() if v['type']==result['collection']]
        elif result is not None:result=ev(result)
        return result,g
