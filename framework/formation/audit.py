"""Finite, explicit-domain contract audit between two formed systems."""
from itertools import product
from system import ModelError, require

def audit(parent, child, path, domains, budget=100000):
    require(parent.selected in child.lineage,"audit source is not an ancestor")
    old=parent.lookup("functions",path)
    require(set(domains)==set(old["inputs"]),"audit domain fields")
    require(all(type(v) is list and v for v in domains.values()),"empty audit domain")
    names=list(old["inputs"])
    accepted=skipped=0
    violations=[]
    unknown=[]
    for values in product(*(domains[n] for n in names)):
        args=dict(zip(names,values))
        require(all(parent.valid(args[n],t) for n,t in old["inputs"].items()),"invalid audit input")
        fuel=[budget]
        try:
            permitted=all(parent._eval(e,args,fuel,0) for e in old["requires"])
        except (ModelError,KeyError,TypeError,IndexError,RecursionError) as e:
            unknown.append({"input":args,"reason":"parent precondition: "+str(e)})
            continue
        if not permitted:
            skipped+=1
            continue
        accepted+=1
        if child.capabilities[path]:
            unknown.append({"input":args,"reason":"external capability requires trusted evidence"})
            continue
        try:
            value=child.call(path,args,budget)
        except ModelError as e:
            message=str(e)
            row={"input":args,"reason":message}
            if "budget" in message or "depth" in message or "nesting limit" in message:
                unknown.append(row)
            else:
                violations.append(row)
            continue
        try:
            if not parent.valid(value,old["result"]):
                violations.append({"input":args,"reason":"parent result type"})
            elif not all(parent._eval(e,{**args,"result":value},fuel,0) for e in old["ensures"]):
                violations.append({"input":args,"reason":"parent postcondition","result":value})
        except (ModelError,KeyError,TypeError,IndexError,RecursionError) as e:
            unknown.append({"input":args,"reason":"parent postcondition: "+str(e)})
    status="FAIL" if violations else "UNKNOWN" if unknown or not accepted else "PASS_FINITE"
    return dict(status=status,accepted=accepted,skipped=skipped,violations=violations,unknown=unknown)

if __name__=="__main__":
    import argparse,json
    from system import System
    p=argparse.ArgumentParser()
    for arg in ("model","parent","child","function","domains"):p.add_argument(arg)
    a=p.parse_args()
    with open(a.model,encoding="utf-8") as f:modules=json.load(f)["modules"]
    with open(a.domains,encoding="utf-8") as f:domains=json.load(f)
    result=audit(System(modules,a.parent),System(modules,a.child),a.function,domains)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(0 if result["status"]=="PASS_FINITE" else 1)
