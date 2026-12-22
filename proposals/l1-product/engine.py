"""Synchronous module execution. The model and instance state are separate values."""
import copy,re,json
from pathlib import Path
LANG=json.loads(Path(__file__).with_name("language.json").read_text())
class Error(ValueError):pass
def need(ok,msg):
    if not ok:raise Error(msg)
def parse(t):
    if t in ("Any","Text","Int","Bool","Null"):return (t,None)
    m=re.fullmatch(r"(List|Map)<(.+)>",t)
    if m:return (m[1],parse(m[2]))
    need(bool(re.fullmatch(r"[A-Za-z_][\w]*(?:::[A-Za-z_][\w]*)?",t)),"invalid type "+t)
    return ("ref",t)
class Engine:
    def __init__(self,system):
        self.s=copy.deepcopy(system);self.mods=self.s["modules"];self.links={}
        for link in self.s["links"]:
            c,r,p,o=(link[k] for k in ("consumer","require","provider","provide"))
            need(c in self.mods and p in self.mods,"unknown module")
            need(r in self.mods[c]["requires"] and o in self.mods[p]["provides"],"unknown port")
            need((c,r) not in self.links,"duplicate connection")
            need(self.mods[c]["requires"][r]==self.mods[p]["provides"][o],"incompatible interface")
            self.links[c,r]=(p,o)
        for name,m in self.mods.items():
            for r in m["requires"]:need((name,r) in self.links,"unconnected port")
            for n,t in m["types"].items():
                need(("fields" in t)^("values" in t),"type must be record or enum")
                for v in t.get("fields",{}).values():self.resolve(v,name)
            for t in m["state"].values():self.resolve(t,name)
            for b in m["behaviors"].values():
                for t in [*b["inputs"].values(),b["result"],*b["locals"].values()]:self.resolve(t,name)
                need(b["entry"] in b["nodes"],"missing entry")
                for node in b["nodes"].values():self.check_node(node,b,m)
                self.check_paths(b)
            for port in m["provides"].values():
                for n,sig in port["operations"].items():
                    need(n in m["behaviors"],"missing behavior")
                    b=m["behaviors"][n]
                    need(sig=={k:b[k] for k in ("inputs","result")},"implementation signature")
            for port in [*m["provides"].values(),*m["requires"].values()]:
                for sig in port["operations"].values():
                    for t in [*sig["inputs"].values(),sig["result"]]:
                        self.resolve(t,name)
                        p=parse(t)
                        while p[0] in ("List","Map"):p=p[1]
                        need(p[0]!="ref" or "::" in p[1],"interface types require qualified names")
    def resolve(self,t,owner):
        k,v=parse(t)
        if k in ("List","Map"):self.resolve_parsed(v,owner)
        if k=="ref":
            mod,key=v.split("::") if "::" in v else (owner,v)
            need(mod in self.mods and key in self.mods[mod]["types"],"unknown type "+v)
    def resolve_parsed(self,p,owner):
        k,v=p
        if k in ("List","Map"):self.resolve_parsed(v,owner)
        elif k=="ref":self.resolve(v,owner)
    def valid(self,v,t,owner,depth=0):
        need(depth<200,"recursive value limit")
        k,x=parse(t)
        if k=="Any":return True
        if k=="Text":return type(v) is str
        if k=="Int":return type(v) is int
        if k=="Bool":return type(v) is bool
        if k=="Null":return v is None
        if k=="List":return type(v) is list and all(self.valid(vv,self.type_text(x),owner,depth+1) for vv in v)
        if k=="Map":return type(v) is dict and all(type(kk) is str and self.valid(vv,self.type_text(x),owner,depth+1) for kk,vv in v.items())
        mod,key=x.split("::") if "::" in x else (owner,x)
        spec=self.mods[mod]["types"][key]
        if "values" in spec:return type(v) is str and v in spec["values"]
        fields=spec["fields"];allowed={n.rstrip("?") for n in fields}
        if type(v) is not dict or set(v)-allowed:return False
        return all((n.rstrip("?") not in v and n.endswith("?")) or
          (n.rstrip("?") in v and self.valid(v[n.rstrip("?")],typ,mod,depth+1)) for n,typ in fields.items())
    @staticmethod
    def type_text(p):
        k,v=p
        return k+"<"+Engine.type_text(v)+">" if k in ("List","Map") else v if k=="ref" else k
    def check_expr(self,e,b):
        k=e["kind"]
        if k=="literal":return
        if k=="var":need(e["name"] in ("input","self",*b["locals"],*b.get("_bound",[])),"unbound "+e["name"]);return
        if k=="op":
            ar=LANG["operators"]
            n=e["name"];need(n in ("and","or") or n in ar,"unknown operator")
            if ar.get(n) is not None:need(len(e["args"])==ar[n],"operator arity")
            for x in e["args"]:self.check_expr(x,b)
        elif k=="record":
            for x in e["fields"].values():self.check_expr(x,b)
        elif k in ("all","count"):
            self.check_expr(e["source"],b)
            self.check_expr(e["test"],{**b,"_bound":[*b.get("_bound",[]),e["name"]]})
        else:raise Error("unknown expression")
    def check_node(self,n,b,m):
        k=n["kind"];nodes=b["nodes"]
        required={k:set(v["fields"]) for k,v in LANG["nodes"].items()}
        need(k in required and required[k]<=n.keys(),"node shape")
        need(set(n)<=required[k]|{"kind"}|set(LANG["nodes"][k].get("optional",[])),"extra node fields")
        for key in ("next","yes","no"):
            if key in n:need(n[key] in nodes,"unknown node")
        if k=="let":need(n["target"] in b["locals"],"undeclared local")
        if k=="set":need(n["target"] in m["state"],"undeclared state")
        if k=="call":
            need(n["port"] in m["requires"],"unknown requirement")
            ops=m["requires"][n["port"]]["operations"]
            need(n["operation"] in ops,"unknown operation")
            need(set(n["arguments"])==set(ops[n["operation"]]["inputs"]),"call arguments")
            if "target" in n:need(n["target"] in b["locals"],"undeclared call result")
            for e in n["arguments"].values():self.check_expr(e,b)
        if "value" in n:self.check_expr(n["value"],b)
    def check_paths(self,b):
        nodes=b["nodes"]; edges={k:[n[x] for x in ("next","yes","no") if x in n] for k,n in nodes.items()}
        reached=set();todo=[b["entry"]]
        while todo:
            n=todo.pop()
            if n not in reached:reached.add(n);todo.extend(edges[n])
        need(reached==set(nodes),"unreachable node")
        exits={k for k,n in nodes.items() if n["kind"] in ("return","fail")}
        while True:
            more=exits|{k for k,v in edges.items() if any(t in exits for t in v)}
            if more==exits:break
            exits=more
        need(reached<=exits,"path without reachable exit")
        # Every incoming path must initialize a local before its use.
        incoming={k:None for k in nodes};incoming[b["entry"]]=set()
        queue=[b["entry"]]
        while queue:
            k=queue.pop();n=nodes[k];bound=incoming[k]
            def reads(e,scope):
                kind=e["kind"]
                if kind=="var":need(e["name"] in scope|{"input","self"},"uninitialized "+e["name"])
                elif kind=="op":
                    for x in e["args"]:reads(x,scope)
                elif kind=="record":
                    for x in e["fields"].values():reads(x,scope)
                elif kind in ("all","count"):
                    reads(e["source"],scope);reads(e["test"],scope|{e["name"]})
            if "value" in n:reads(n["value"],bound)
            for e in n.get("arguments",{}).values():reads(e,bound)
            after=bound|({n["target"]} if n["kind"] in ("let","call") and "target" in n else set())
            for dest in edges[k]:
                old=incoming[dest];new=after if old is None else old&after
                if old is None or new!=old:incoming[dest]=new;queue.append(dest)
    def evaluate(self,e,env,budget):
        budget[0]-=1;need(budget[0]>=0,"execution budget")
        k=e["kind"]
        if k=="literal":return copy.deepcopy(e["value"])
        if k=="var":return env[e["name"]]
        if k=="record":return {k:self.evaluate(v,env,budget) for k,v in e["fields"].items()}
        if k in ("all","count"):
            xs=self.evaluate(e["source"],env,budget)
            vals=(self.evaluate(e["test"],{**env,e["name"]:x},budget) for x in xs)
            return all(vals) if k=="all" else sum(bool(v) for v in vals)
        name=e["name"];ev=lambda x:self.evaluate(x,env,budget)
        if name=="and":return all(ev(x) for x in e["args"])
        if name=="or":return any(ev(x) for x in e["args"])
        args=[ev(x) for x in e["args"]]
        ops={"get":lambda a,k:a[k],"has":lambda a,k:k in a,"eq":lambda a,b:type(a)==type(b) and a==b,
             "contains":lambda a,b:b in a,"not":lambda a:not a,"keys":lambda a:list(a),
             "values":lambda a:list(a.values()),"add":lambda a,b:a+b,"sub":lambda a,b:a-b,"lt":lambda a,b:a<b}
        return ops[name](*args)
    def initial(self,values):
        need(set(values)==set(self.mods),"module state set")
        for m,s in self.mods.items():
            need(set(values[m])==set(s["state"]),"state fields")
            for k,t in s["state"].items():need(self.valid(values[m][k],t,m),"state type")
        return copy.deepcopy(values)
    def execute(self,module,port,operation,inputs,state,budget=1000000):
        staged=self.initial(state);fuel=[budget]
        try:
            result=self._invoke(module,port,operation,inputs,staged,fuel,0)
            self.initial(staged)
            return result,staged
        except (KeyError,TypeError,IndexError,RecursionError) as e:raise Error("execution failed: "+str(e)) from e
    def _invoke(self,mod,port,op,inputs,state,fuel,depth):
        need(depth<100,"call depth")
        m=self.mods[mod];sig=m["provides"][port]["operations"][op];b=m["behaviors"][op]
        need(set(inputs)==set(sig["inputs"]),"input fields")
        for k,t in sig["inputs"].items():need(self.valid(inputs[k],t,mod),"input type "+k)
        env={"input":copy.deepcopy(inputs),"self":copy.deepcopy(state[mod])}
        pos=b["entry"]
        while True:
            fuel[0]-=1;need(fuel[0]>=0,"execution budget")
            n=b["nodes"][pos];kind=n["kind"];ev=lambda x:self.evaluate(x,env,fuel)
            if kind=="return":
                result=ev(n["value"]);need(self.valid(result,b["result"],mod),"result type");return result
            if kind=="fail":raise Error(str(ev(n["value"])))
            if kind=="branch":
                v=ev(n["value"]);need(type(v) is bool,"branch type")
                pos=n["yes"] if v else n["no"];continue
            if kind in ("let","set"):
                target=n["target"];v=ev(n["value"])
                t=b["locals"][target] if kind=="let" else m["state"][target]
                need(self.valid(v,t,mod),"assignment type")
                if kind=="let":env[target]=v
                else:state[mod][target]=v;env["self"][target]=copy.deepcopy(v)
            if kind=="call":
                p,provided=self.links[mod,n["port"]]
                result=self._invoke(p,provided,n["operation"],{k:ev(v) for k,v in n["arguments"].items()},state,fuel,depth+1)
                env["self"]=copy.deepcopy(state[mod])
                if "target" in n:
                    need(self.valid(result,b["locals"][n["target"]],mod),"call result type")
                    env[n["target"]]=result
            pos=n["next"]
