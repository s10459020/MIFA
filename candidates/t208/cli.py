"""Inspect or run a candidate model. State is explicit JSON input/output."""
import argparse, json
from pathlib import Path
from runtime import Model, State, Ref, Invalid
ROOT=Path(__file__).parent
def decode(v):
    if isinstance(v,dict):
        if set(v)=={'$ref'}:return Ref(*v['$ref'])
        return {k:decode(x) for k,x in v.items()}
    if isinstance(v,list):return [decode(x) for x in v]
    return v
def encode(v):
    if isinstance(v,Ref):return {'$ref':[v.type,v.id]}
    if isinstance(v,dict):return {k:encode(x) for k,x in v.items()}
    if isinstance(v,list):return [encode(x) for x in v]
    return v
def load_state(data):
    s=State()
    for row in data.get('rows',[]):
        key=(row['type'],row['id'])
        if key in s.rows:raise Invalid('duplicate row')
        s.rows[key]=row['value']
    for r in data.get('links',[]):s.links.add((r[0],Ref(*r[1]),Ref(*r[2])))
    return s
def dump_state(s):
    return {'rows':[{'type':t,'id':i,'value':v} for (t,i),v in sorted(s.rows.items())],
            'links':sorted([[r,[a.type,a.id],[b.type,b.id]] for r,a,b in s.links])}
def main():
    p=argparse.ArgumentParser()
    p.add_argument('command',choices=['check','run']);p.add_argument('module')
    p.add_argument('--function');p.add_argument('--inputs',default='{}');p.add_argument('--state')
    a=p.parse_args()
    try:
        m=Model(ROOT/'modules',a.module)
        if a.command=='check':
            print(json.dumps({'valid':True,'modules':sorted(m.modules),'functions':len(m.functions)},ensure_ascii=False));return
        if not a.function:raise Invalid('--function required')
        s=load_state(json.loads(Path(a.state).read_text()) if a.state else {})
        m.validate_state(s)
        v,s=m.call(a.function,decode(json.loads(a.inputs)),s)
        print(json.dumps({'result':encode(v),'state':dump_state(s)},ensure_ascii=False,indent=2))
    except (Invalid,ValueError,KeyError,OSError,TypeError) as e:
        p.exit(1,str(e)+'\n')
if __name__=='__main__':main()
