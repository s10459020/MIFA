"""Model-independent offline reader. Requires Graphviz only when generating HTML."""
import argparse
import html
import json
import subprocess
from pathlib import Path
from system import System, typ_parts
from document import read
from views import expr, type_refs

def q(x): return json.dumps(str(x),ensure_ascii=False)
def esc(x): return html.escape(str(x))
def svg(lines):
    p=subprocess.run(["dot","-Tsvg"],input="\n".join(lines),text=True,capture_output=True,check=True)
    return p.stdout[p.stdout.index("<svg"):]

def graph():
    return ['digraph G {','graph [bgcolor="transparent", rankdir=TB, pad=0.25];',
            'node [fontname="Noto Sans CJK TC", fontsize=11, color="#475569"];',
            'edge [fontname="Noto Sans CJK TC", fontsize=10, color="#64748b"];']

def ancestry(system):
    g=graph()
    for m in system.lineage:
        g.append(q(m)+' [shape=box, style="rounded,filled", fillcolor="#e2e8f0"];')
    for child in system.lineage:
        for parent in sorted(system.declarations[child]["extends"]):
            g.append(q(child)+' -> '+q(parent)+' [arrowhead=empty, label="extends"];')
    return svg(g+["}"])

def structure(system, component, focus=None):
    data=system.components[component];g=graph()
    types=data["types"] if focus is None else {focus:data["types"][focus]}
    for path,d in types.items():
        rows=[path]
        if d["kind"]=="record":rows += [n+" : "+t for n,t in d["fields"].items()]
        elif d["kind"]=="enum":rows += d["values"]
        else:rows += d["variants"]
        label='<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="5">'
        label+='<TR><TD BGCOLOR="#dbeafe"><B>'+esc(rows[0])+'</B></TD></TR>'
        for row in rows[1:]:label+='<TR><TD ALIGN="LEFT">'+esc(row)+'</TD></TR>'
        label+='</TABLE>'
        g.append(q(path)+' [shape=plain, label=<'+label+'>];')
    for path,d in types.items():
        refs=d.get("variants",[]) if d["kind"]=="union" else [r for t in d.get("fields",{}).values() for r in type_refs(t)]
        for r in sorted(set(refs)):
            if r!=path:
                if r not in types:g.append(q(r)+' [shape=box, style="rounded", color="#94a3b8"];')
                g.append(q(path)+' -> '+q(r)+' [arrowhead=vee];')
    return svg(g+["}"]) if types else ""

def activity(f):
    g=graph();counter=[0]
    def node(label,shape="box",extra='style="rounded,filled", fillcolor="#eff6ff"'):
        n="n"+str(counter[0]);counter[0]+=1
        if len(label)>100:label=label[:97]+"…"
        g.append(n+' [label='+q(label)+', shape='+shape+', '+extra+'];')
        return n
    def edge(a,b,label=""):
        g.append(a+" -> "+b+(" [label="+q(label)+"]" if label else "")+";")
    end=node("","doublecircle",'width=0.18, height=0.18, fixedsize=true, style=filled, fillcolor="#334155"')
    fail=None
    if f["requires"] or f["ensures"]:
        fail=node("契約失敗","box",'style="rounded,filled", fillcolor="#fee2e2"')
        edge(fail,end)
    post=end
    for e in reversed(f["ensures"]):
        n=node(expr(e),"diamond",'style=filled, fillcolor="#fef3c7"')
        edge(n,post,"是");edge(n,fail,"否");post=n
    result_check=node("檢查回傳型別")
    edge(result_check,post)
    def block(stmts,following):
        current=following
        for stmt in reversed(stmts):
            k,v=next(iter(stmt.items()))
            if k=="return":
                n=node("return "+expr(v));edge(n,result_check)
            elif k=="let":
                n=node(v[0]+" = "+expr(v[1]));edge(n,current)
            elif k in ("perform", "verify"):
                n=node(k+" "+v["bind"]+" · "+v["capability"]);edge(n,current)
            else:
                a=block(v[1],current);b=block(v[2],current)
                n=node(expr(v[0]),"diamond",'style=filled, fillcolor="#fef3c7"')
                edge(n,a,"是");edge(n,b,"否")
            current=n
        return current
    entry=block(f["body"],end)
    for e in reversed(f["requires"]):
        n=node(expr(e),"diamond",'style=filled, fillcolor="#fef3c7"')
        edge(n,entry,"是");edge(n,fail,"否");entry=n
    inp=node("檢查輸入型別")
    start=node("","circle",'width=0.15, height=0.15, fixedsize=true, style=filled, fillcolor="#334155"')
    edge(start,inp);edge(inp,entry)
    return svg(g+["}"])

def render(model,selected):
    s=System(model["modules"],selected)
    sections=['<section><h2>模組形成</h2>'+ancestry(s)+'</section>']
    nav=[]
    for i,(c,data) in enumerate(s.components.items()):
        ident="component"+str(i);nav.append('<a href="#'+ident+'">'+esc(c)+'</a>')
        section='<section id="'+ident+'"><h2>'+esc(c)+'</h2>'
        if data["types"]:
            section+='<h3>型別結構</h3>'
            for path in data["types"]:
                section+='<details open><summary>'+esc(path)+'</summary>'+structure(s,c,path)+'</details>'
        section+='<h3>有效成員</h3><table><tr><th>名稱</th><th>來源</th></tr>'
        for category in ("types","functions"):
            for p in data[category]:
                section+='<tr><td>'+esc(p)+'</td><td>'+esc(s.origins[category,p])+'</td></tr>'
        section+='</table>'
        for path,origins in s.enum_origins.items():
            if path.split(".")[0] == c:
                section+='<h3>'+esc(path)+' 的值來源</h3><table><tr><th>值</th><th>來源</th></tr>'
                for value,origin in sorted(origins.items()):
                    section+='<tr><td>'+esc(value)+'</td><td>'+esc(origin)+'</td></tr>'
                section+='</table>'
        for p,f in data["functions"].items():
            section+='<details open><summary>'+esc(p)+'</summary>'+activity(f)
            section+='<details><summary>函式宣告</summary><pre>'+esc(json.dumps(f,ensure_ascii=False,indent=2))+'</pre></details></details>'
        sections.append(section+'</section>')
    css = '''
*{box-sizing:border-box}body{margin:0;background:#f1f5f9;color:#1e293b;font:16px/1.6 system-ui,"Noto Sans CJK TC",sans-serif}
main{max-width:1100px;margin:auto;padding:24px}section,header{background:white;border-radius:14px;padding:22px;margin:14px 0}
h1,h2,h3{line-height:1.3}nav{display:flex;gap:12px;flex-wrap:wrap}a{color:#2563eb}svg{max-width:100%;height:auto;display:block;margin:14px auto}
details{border:1px solid #cbd5e1;border-radius:8px;margin:10px 0;padding:10px}summary{cursor:pointer;font-weight:600}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f8fafc;padding:12px}table{border-collapse:collapse;width:100%}td,th{text-align:left;border-bottom:1px solid #e2e8f0;padding:6px}
'''
    return ('<!doctype html><html lang="zh-Hant"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>'+esc(selected)+'</title><style>'+css+'</style><main><header><h1>'+
            esc(selected)+'</h1><nav>'+''.join(nav)+'</nav></header>'+''.join(sections)+'</main></html>')

def main():
    p=argparse.ArgumentParser()
    p.add_argument("model");p.add_argument("module");p.add_argument("output")
    a=p.parse_args()
    model=read(a.model)
    Path(a.output).write_text(render(model,a.module),encoding="utf-8")
if __name__=="__main__": main()
