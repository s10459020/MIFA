"""Generate a self-contained reader from the same model loaded by the engine."""
import argparse
import json
from html import escape
from pathlib import Path
from engine import Engine
from views import package_view, class_view, activity_view, expression

def h(v): return escape(str(v), quote=True)

def diagram(nodes, edges, activity=False):
    if not nodes: return '<p>∅</p>'
    box_width=360 if activity else 550
    width=box_width+50+max(30, 12*len(edges))
    pos={}
    y=50 if activity else 22
    for key,label,rows in nodes:
        height=(82 if activity and label.endswith("decision") else 54)+19*len(rows)
        pos[key]=(20,y,box_width,height)
        y+=height+40
    parts=[f'<svg viewBox="0 0 {width} {y}" role="img" xmlns="http://www.w3.org/2000/svg">',
           '<defs><marker id="arr" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M 0 0 L 8 4 L 0 8 Z" fill="#64748b"/></marker></defs>']
    if activity:
        parts.append('<circle cx="200" cy="12" r="8" fill="#193148"/><path d="M 200 20 V 50" stroke="#64748b" marker-end="url(#arr)"/>')
    for i,(a,b,label) in enumerate(edges):
        if a not in pos or b not in pos: continue
        x,y0,w,ht=pos[a];xx,yy,ww,hh=pos[b]
        lane=box_width+30+12*i
        path=f'M {x+w} {y0+ht/2} H {lane} V {yy+hh/2} H {xx+ww}'
        arrow=' marker-end="url(#arr)"' if activity else ''
        parts.append(f'<path d="{path}" fill="none" stroke="#64748b"{arrow}/>')
        if label: parts.append(f'<text x="{x+w-6}" y="{y0+ht/2-4}" text-anchor="end" font-size="12">{h(label)}</text>')
    for key,label,rows in nodes:
        x,y0,w,ht=pos[key]
        if activity and label.endswith("decision"):
            cx=x+w/2;cy=y0+ht/2
            parts.append(f'<path d="M {cx} {y0} L {x+w} {cy} L {cx} {y0+ht} L {x} {cy} Z" fill="#fff2d8" stroke="#334155"/>')
            parts.append(f'<text x="{cx}" y="{cy}" text-anchor="middle">{h(label)}</text>')
            continue
        parts.append(f'<rect x="{x}" y="{y0}" width="{w}" height="{ht}" rx="{10 if activity else 2}" fill="white" stroke="#334155"/>')
        parts.append(f'<text x="{x+12}" y="{y0+24}" font-weight="bold">{h(label)}</text>')
        if activity and label.endswith("return"):
            cx=x+w/2; bottom=y0+ht
            parts.append(f'<path d="M {cx} {bottom} v 10" stroke="#64748b"/><circle cx="{cx}" cy="{bottom+18}" r="8" fill="white" stroke="#193148"/><circle cx="{cx}" cy="{bottom+18}" r="4" fill="#193148"/>')
        if rows: parts.append(f'<path d="M {x} {y0+34} H {x+w}" stroke="#94a3b8"/>')
        for i,row in enumerate(rows):
            parts.append(f'<text x="{x+12}" y="{y0+51+i*19}" font-size="14">{h(row)}</text>')
    return ''.join(parts)+'</svg>'

def render(engine):
    out=['<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><title>MIFA</title>',
         '<style>body{font:16px system-ui;color:#193148;max-width:1000px;margin:24px auto;padding:0 16px;background:#f1f5f9}section{background:white;padding:18px;border-radius:12px;margin:14px 0}svg{width:100%;max-width:640px;font-family:system-ui}pre{white-space:pre-wrap;overflow-wrap:anywhere}a{color:#08776e}</style><h1>MIFA</h1><nav>']
    for i,m in enumerate(engine.modules):
        out.append(f'<a href="#m{i}">{h(m)}</a> ')
    out.append('</nav>')
    deps=sorted(engine.dependencies)
    out.append('<section><h2>Module</h2><ul>'+''.join(f'<li>{h(a)} → {h(b)}</li>' for a,b in deps)+'</ul><details><summary>PlantUML</summary><pre>'+h(package_view(engine))+'</pre></details></section>')
    for i,(name,m) in enumerate(engine.modules.items()):
        out.append(f'<section id="m{i}"><h2>{h(name)}</h2>')
        nodes=[];edges=[]
        for key,t in m['types'].items():
            rows=[]
            for k,p in t['properties'].items():
                rows.append(('+' if p['visibility']=='public' else '-')+k+' : '+p['type'])
                try:
                    target,typ,_=engine.resolve(p['type'],'types',name,False)
                    if target==name and typ!=key: edges.append((key,typ,k))
                except ValueError: pass
            nodes.append((key,key+'  '+t['visibility'],rows))
        out.append('<h3>Class</h3>'+diagram(nodes,edges))
        out.append('<details><summary>PlantUML</summary><pre>'+h(class_view(engine,name))+'</pre></details>')
        for key,b in m['behaviors'].items():
            out.append('<h3>'+h(key)+'</h3>')
            nodes=[];edges=[]
            for n in [b['entry']]+[k for k in b['nodes'] if k!=b['entry']]:
                v=b['nodes'][n]
                rows=[expression(v['value'])] if 'value' in v else []
                nodes.append((n,n+' · '+v['kind'],rows))
                for k in ('next','yes','no'):
                    if k in v: edges.append((n,v[k],k))
            out.append(diagram(nodes,edges,True))
            try: out.append('<details><summary>PlantUML</summary><pre>'+h(activity_view(engine,name+'::'+key,name))+'</pre></details>')
            except ValueError as e: out.append('<p>'+h(e)+'</p>')
        out.append('<details><summary>Source</summary><pre>'+h(json.dumps(m,ensure_ascii=False,indent=2))+'</pre></details></section>')
    return ''.join(out)+'</html>'

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--meta',default=str(Path(__file__).with_name('model.json')))
    p.add_argument('--module',action='append',default=[])
    p.add_argument('--out',default='reader.html')
    a=p.parse_args()
    load=lambda p:json.loads(Path(p).read_text())
    e=Engine(load(a.meta),[load(p) for p in a.module])
    Path(a.out).write_text(render(e))
