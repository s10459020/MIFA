import argparse
import json
from pathlib import Path
from system import System, ModelError

D = Path(__file__).parent
def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def main():
    p=argparse.ArgumentParser(description="MIFA L1 candidate interpreter")
    sub=p.add_subparsers(dest="command",required=True)
    check=sub.add_parser("check")
    check.add_argument("model")
    run=sub.add_parser("run")
    run.add_argument("model");run.add_argument("module");run.add_argument("function")
    run.add_argument("inputs",help="JSON object")
    run.add_argument("--budget",type=int,default=100000)
    args=p.parse_args()
    try:
        model=read(args.model)
        if args.command=="check":
            for m in model["modules"]: System(model["modules"],m)
            print("OK")
        else:
            s=System(model["modules"],args.module)
            print(json.dumps(s.call(args.function,json.loads(args.inputs),args.budget),ensure_ascii=False))
    except (ModelError,KeyError,TypeError,ValueError,OSError) as e:
        p.exit(1,"ERROR: "+str(e)+"\n")
if __name__=="__main__": main()
