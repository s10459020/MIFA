"""Local single-writer command adapter. The model remains read-only."""
import argparse,json,os,tempfile
from pathlib import Path
from runtime import Runtime,Rejected,Unknown,empty_graph
from graph import ref

def tokens(text):
    dec=json.JSONDecoder();out=[];pos=0
    while pos<len(text):
        if text[pos].isspace():pos+=1;continue
        if text[pos] in '"[{':
            value,end=dec.raw_decode(text,pos)
            if end<len(text) and not text[end].isspace():raise Rejected('argument separator')
            out.append(value);pos=end
        else:
            end=pos
            while end<len(text) and not text[end].isspace():end+=1
            raw=text[pos:end]
            try:value=json.loads(raw)
            except ValueError:value=raw
            out.append(value);pos=end
    return out

def resolve(r,words,g):
    if not words or type(words[0]) is not str:raise Rejected('missing command')
    cmd=words[0];ops={k:v for k,v in r.operations.items() if k not in r.modules['Core']['operations']}
    if cmd not in ops:
        matches=[(k,o) for k,o in g['objects'].items() if o['attrs']['id']==cmd]
        if len(matches)!=1 or len(words)!=1:raise Rejected('missing or ambiguous command')
        key,o=matches[0]
        policies=[p for p in r.model.get('entry',[]) if p['element']==o['type']]
        return None,{'instance':{'$ref':key},'operations':[
            f for p in policies for f in p['cases'].get(o['attrs'][p['attribute']],[])]}
    spec=ops[cmd];fields=list(spec['inputs'].items());args=words[1:]
    if len(args)>len(fields):raise Rejected('extra arguments')
    inputs={}
    for (name,t),v in zip(fields,args):
        if isinstance(t,str) and t in r.model['references'] and type(v) is str:
            v=ref(r.model['references'][t],v)
        inputs[name]=v
    return cmd,inputs

def save(path,g):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=path.name+'.')
    try:
        with os.fdopen(fd,'w') as f:
            json.dump(g,f,ensure_ascii=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def main():
    p=argparse.ArgumentParser();p.add_argument('--state',type=Path,required=True)
    p.add_argument('--decisions',type=Path);p.add_argument('command');a=p.parse_args()
    r=Runtime();g=json.loads(a.state.read_text()) if a.state.exists() else empty_graph()
    r.check_graph(g)
    op,inputs=resolve(r,tokens(a.command),g)
    if op is None:print(json.dumps(inputs,ensure_ascii=False,indent=2));return
    decisions=iter(json.loads(a.decisions.read_text()) if a.decisions else [])
    def driver(flow,node,graph,inputs):
        try:answer=next(decisions)
        except StopIteration:raise Unknown('decision required at '+flow+'/'+node['id'],graph)
        if answer['flow']!=flow or answer['node']!=node['id']:raise Unknown('decision mismatch')
        return tuple(answer['call']) if 'call' in answer else answer['choice']
    try:
        if r.operations[op]['flow']:result,new=r.run_flow(op,inputs,g,driver)
        else:result,new=r.invoke(op,inputs,g)
    except Unknown as e:
        # A flow may have committed earlier operations. Retain only the authoritative graph.
        if e.state is not None and set(e.state)=={'objects','links'}:save(a.state,e.state)
        raise
    save(a.state,new)
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':
    try:main()
    except (Rejected,ValueError) as e:raise SystemExit(str(e))
