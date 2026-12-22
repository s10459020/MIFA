"""Run the model's own evaluator over its full model validation function."""
import json,time
from pathlib import Path
from kernel import Kernel
here=Path(__file__).parent
m=json.loads((here/'model.json').read_text());f=m['functions']
budget=50000000000;k=Kernel(f,budget);start=time.monotonic()
print('Starting full self interpretation',flush=True)
result=k.call('eval',[f['validate_model']['body'],{'model':m},f])
print(json.dumps({'result':result,'steps':budget-k.fuel,'seconds':round(time.monotonic()-start,2)},ensure_ascii=False),flush=True)
if result is not True:raise SystemExit(1)
