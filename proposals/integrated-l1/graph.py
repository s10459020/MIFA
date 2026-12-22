"""Host graph primitives. Inputs and outputs are values. Mutations return new graphs."""
from copy import deepcopy
import json

class GraphFault(ValueError): pass

def obj(g,r):
    if type(r) is not dict or set(r)!={"$ref"} or r["$ref"] not in g["objects"]:
        raise GraphFault("unknown instance reference")
    return g["objects"][r["$ref"]]
def get(g,r,k):
    o=obj(g,r)
    if k not in o["attrs"]: raise GraphFault("unknown attribute "+k)
    return deepcopy(o["attrs"][k])
def create(g,t,attrs):
    if type(attrs) is not dict or type(attrs.get("id")) is not str or not attrs["id"]:
        raise GraphFault("invalid instance id")
    key=t+":"+attrs["id"]
    if key in g["objects"]: raise GraphFault("duplicate instance")
    out=deepcopy(g);out["objects"][key]={"type":t,"attrs":deepcopy(attrs)}
    return out
def ref(t,ident): return {"$ref":t+":"+ident}
def set_(g,r,k,v):
    obj(g,r)
    if k=="id": raise GraphFault("identity is immutable")
    if k not in obj(g,r)["attrs"]: raise GraphFault("unknown attribute "+k)
    out=deepcopy(g);obj(out,r)["attrs"][k]=deepcopy(v);return out
def delete(g,r):
    obj(g,r);key=r["$ref"];out=deepcopy(g);del out["objects"][key]
    for rel,pairs in out["links"].items():
        out["links"][rel]=[p for p in pairs if key not in p]
    return out
def link(g,rel,a,b,remove=False):
    obj(g,a);obj(g,b);pair=[a["$ref"],b["$ref"]]
    out=deepcopy(g);pairs=out["links"].setdefault(rel,[])
    if remove:
        if pair not in pairs: raise GraphFault("missing link")
        pairs.remove(pair)
    else:
        if pair in pairs: raise GraphFault("duplicate link")
        pairs.append(pair)
    return out
def neighbors(g,rel,r):
    obj(g,r)
    return [{"$ref":b} for a,b in g["links"].get(rel,[]) if a==r["$ref"]]
def collection(g,t): return [{"$ref":k} for k,v in g["objects"].items() if v["type"]==t]
def unique(g,t):
    ids=[obj(g,r)["attrs"]["id"] for r in collection(g,t)]
    return len(ids)==len(set(ids))
def acyclic(g,rel):
    edges={}
    for a,b in g["links"].get(rel,[]): edges.setdefault(a,[]).append(b)
    active=set();done=set()
    def visit(a):
        if a in active:return False
        if a in done:return True
        active.add(a)
        if not all(visit(b) for b in edges.get(a,[])):return False
        active.remove(a);done.add(a);return True
    return all(visit(a) for a in edges)
def merge(a,b):
    def parse(x):
        if type(x) is not str:raise GraphFault("note must be JSON text")
        try:v=json.loads(x)
        except ValueError as e:raise GraphFault("invalid note JSON") from e
        if type(v) is not dict:raise GraphFault("note must be an object")
        return v
    if a is None and b is None:return None
    if a is None:parse(b);return b
    if b is None:parse(a);return a
    left,right=parse(a),parse(b);out=deepcopy(left)
    for k,v in right.items():
        if k=="sections" and k in out:
            if type(out[k]) is not list or type(v) is not list:raise GraphFault("invalid sections")
            merged=[];seen={}
            for section in [*out[k],*v]:
                if type(section) is not dict or type(section.get("id")) is not str:raise GraphFault("invalid section")
                ident=section["id"]
                if ident in seen:
                    if seen[ident]!=section:raise GraphFault("section conflict")
                else:seen[ident]=section;merged.append(section)
            out[k]=merged
        elif k in out and out[k]!=v:raise GraphFault("note conflict")
        else:out[k]=deepcopy(v)
    return json.dumps(out,ensure_ascii=False,separators=(",",":"))
def percent(a,b):return None if b==0 else 100*a/b
GRAPH_PRIMITIVES={
 "ref_key":lambda t,i:t+":"+i,"graph_incoming":lambda g,r,t:[{"$ref":a} for a,b in g["links"].get(r,[]) if b==t["$ref"]],
 "graph_get":get,"graph_create":create,"graph_set":set_,"graph_delete":delete,
 "graph_link":link,"graph_unlink":lambda g,r,a,b:link(g,r,a,b,True),
 "graph_neighbors":neighbors,"graph_collection":collection,
 "graph_count":lambda g,t:len(collection(g,t)),"graph_unique":unique,"graph_acyclic":acyclic,
 "nonblank":lambda s:bool(s.strip()) if type(s) is str else False,
 "merge":merge,"percent":percent,
}
