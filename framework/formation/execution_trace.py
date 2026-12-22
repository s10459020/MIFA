"""Capture actual function calls and results from a reference execution."""
from copy import deepcopy
import json
from system import System, ModelError

class TracedSystem(System):
    def __init__(self,modules,selected):
        super().__init__(modules,selected)
        self.events=[]
        self.stack=[]
    def _call(self,path,inputs,fuel,depth):
        caller=self.stack[-1] if self.stack else None
        self.events.append(dict(kind="call",caller=caller,path=path,inputs=deepcopy(inputs),
                                origin=self.origins.get(("functions",path))))
        self.stack.append(path)
        try:
            result=super()._call(path,inputs,fuel,depth)
            self.events.append(dict(kind="return",caller=caller,path=path,result=deepcopy(result)))
            return result
        except ModelError as e:
            self.events.append(dict(kind="error",caller=caller,path=path,reason=str(e)))
            raise
        finally:
            self.stack.pop()

def markdown(events):
    components=sorted({e["path"].split(".")[0] for e in events} |
                      {e["caller"].split(".")[0] for e in events if e["caller"]})
    ids={c:"p"+str(i) for i,c in enumerate(components)}
    out=["# 實測呼叫順序","","\x60\x60\x60mermaid","sequenceDiagram","  participant user as 呼叫者"]
    out += ["  participant "+ids[c]+" as "+c for c in components]
    for e in events:
        target=ids[e["path"].split(".")[0]]
        caller=ids[e["caller"].split(".")[0]] if e["caller"] else "user"
        if e["kind"]=="call":
            label=e["path"].split(".")[1]+" "+json.dumps(e["inputs"],ensure_ascii=False)
            out.append("  "+caller+"->>"+target+": "+label.replace("\n"," ").replace(";","#59;"))
        else:
            label=json.dumps(e.get("result"),ensure_ascii=False) if e["kind"]=="return" else "錯誤 "+e["reason"]
            out.append("  "+target+"-->>"+caller+": "+label.replace("\n"," ").replace(";","#59;"))
    return "\n".join(out+["\x60\x60\x60","","此圖由參考執行器的實際呼叫紀錄產生。",""])

if __name__=="__main__":
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser()
    for n in ("model","module","function","inputs","output_prefix"):p.add_argument(n)
    a=p.parse_args()
    model=json.loads(Path(a.model).read_text(encoding="utf-8"))
    system=TracedSystem(model["modules"],a.module)
    system.call(a.function,json.loads(a.inputs))
    prefix=Path(a.output_prefix)
    prefix.with_suffix(".json").write_text(json.dumps(system.events,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    prefix.with_suffix(".md").write_text(markdown(system.events),encoding="utf-8")
