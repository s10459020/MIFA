"""Read-only candidate HTML viewer. Graphs are derived from the loaded model."""
import argparse, html, json, pathlib, subprocess
from runtime import Model
def q(x):return json.dumps(str(x),ensure_ascii=False)
def esc(x):return html.escape(str(x))
def svg(nodes,edges):
    lines=['digraph G {','rankdir=TB;','node [shape=box, fontname="sans-serif"];']
    for k,(label,shape) in nodes.items():lines.append(q(k)+' [label='+q(label)+',shape='+shape+'];')
    for a,b,label in edges:lines.append(q(a)+' -> '+q(b)+' [label='+q(label)+'];')
    lines.append('}')
    out=subprocess.run(['dot','-Tsvg'],input='\n'.join(lines),text=True,capture_output=True,check=True).stdout
    return out[out.index('<svg'):]
def flowchart(f):
    nodes={};edges=[]
    for key,n in f['steps'].items():
        kind=n['kind']; label=key+' · '+n.get('name',kind)
        if kind=='perform':label+='\n'+n['perform']['instruction']
        if kind=='verify':label+='\n'+n['verify']['criteria'][0]
        if kind=='end':label+=' · '+n['result']
        nodes[key]=(label,'diamond' if kind in ('perform','verify') else 'oval' if kind=='end' else 'box')
        for k in ('next','success','failure'):
            if k in n:edges.append((key,n[k],k))
        for label,to in n.get('branches',{}).items():edges.append((key,to,label))
    return svg(nodes,edges)
def render(folder,selected):
    m=Model(folder,selected)
    nodes={n:(n,'box') for n in sorted(m.modules)};edges=[]
    for n in sorted(m.modules):
        for p in m.docs[n].get('extends',[]):edges.append((p,n,'extends'))
    source=svg(nodes,edges)
    def type_label(k,v):
        if v['kind']=='record':return k+'\n'+'\n'.join(n+': '+t for n,t in v['fields'].items())
        if v['kind']=='enum':return k+'\n'+', '.join(v['values'])
        return k+'\n'+' | '.join(v['variants'])
    records={k:(type_label(k,v),'box') for k,v in m.types.items()}
    links=[]
    for k,v in m.types.items():
        for t in v.get('variants',[]):
            if t in records:links.append((k,t,'variant'))
        for n,t in v.get('fields',{}).items():
            t=t.rstrip('?')
            for prefix in ('Ref<','List<','Map<'):
                if t.startswith(prefix) and t.endswith('>'):t=t[len(prefix):-1]
            if t in records:links.append((k,t,n))
    for k,v in m.relations.items():links.append((v['from'],v['to'],k+' '+v['to_card']))
    structures=[]
    for key,value in records.items():
        relevant=[e for e in links if key in e[:2]]
        subset={key:value}
        for a,b,_ in relevant:
            subset[a]=records[a];subset[b]=records[b]
        structures.append('<details><summary>'+esc(key)+'</summary>'+svg(subset,relevant)+'</details>')
    sections=[]
    for name,f in m.functions.items():
        body=f['body']; graph=''
        for s in body:
            if 'flow' in s:graph+=flowchart(s['flow'])
        if not graph:
            def label(s):
                k,v=next(iter(s.items()))
                if k=='set':return v[0]+' = '+v[1]
                if k=='create':return 'create '+v['type']+' as '+v['bind']
                if k=='return':return 'return '+v
                if k in ('perform','verify'):return k+' · '+v['capability']
                return k+' '+str(v)[:100]
            ns={str(i):(label(s),'box') for i,s in enumerate(body)}
            graph=svg(ns,[(str(i),str(i+1),'') for i in range(len(body)-1)]) if ns else ''
        sections.append('<details><summary>'+esc(name)+'</summary><p>'+esc(f.get('description',''))+'</p>'+graph+
                        '<pre>'+esc(json.dumps(f,ensure_ascii=False,indent=2))+'</pre></details>')
    return '''<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><title>Model view</title>
    <style>body{font:16px/1.6 system-ui;max-width:1100px;margin:2em auto;padding:0 1em;color:#172033}svg{max-width:100%;height:auto}pre{overflow:auto;background:#f2f5f9;padding:1em}details{border:1px solid #ccd4df;margin:.6em 0;padding:.7em}summary{cursor:pointer;font-weight:600}</style>
    <h1>'''+esc(selected)+'''</h1><nav><a href="#sources">模組來源</a> · <a href="#types">型別與關係</a> · <a href="#functions">函式與流程</a></nav>
    <h2 id="sources">模組來源</h2>'''+source+'<h2 id="types">型別與關係</h2>'+''.join(structures)+'<h2 id="functions">函式與流程</h2>'+''.join(sections)+'</html>'
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('module');p.add_argument('output');a=p.parse_args()
    pathlib.Path(a.output).write_text(render(pathlib.Path(__file__).parent/'modules',a.module),encoding='utf-8')
