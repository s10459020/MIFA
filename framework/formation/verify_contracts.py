"""Reproduce the finite contract evidence for L1 formation."""
import json
from pathlib import Path
from system import System
from audit import audit
D=Path(__file__).parent
def check(model,source,target,path,domains):
    modules=json.loads((D/"tests"/"fixtures"/(model+".json")).read_text())["modules"]
    return audit(System(modules,source),System(modules,target),path,domains)
def main():
    results={
      "shared_function":check("example","Base","C","sys2.fun_add",{"x":[-2,0,2],"y":[-1,0,3]}),
      "redefinition_A":check("resolution","A","C","math.calc",{"x":[-1,0,2]}),
      "redefinition_B":check("resolution","B","C","math.calc",{"x":[-1,0,2]})}
    (D/"AUDIT.json").write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n")
    if any(r["status"]!="PASS_FINITE" for r in results.values()):raise SystemExit(1)
    print("PASS_FINITE:", ", ".join(results))
if __name__=="__main__":main()
