"""Generate an offline, framework-independent reading view of a model."""
import json,html,math
from pathlib import Path
from collections import defaultdict,deque
from itertools import count
HERE=Path(__file__).parent
ids=count()
def esc(x):return html.escape(str(x),quote=True)
def anchor(x):return 'id-'+''.join(c if c.isalnum() or c in '-_' else '-' for c in x)
def link(x):return '<a href="#'+anchor(x)+'">'+esc(x)+'</a>'
def typename(t):
    if isinstance(t,str):return t
    k=t['kind']
    if k in ('list','map'):return k+'<'+typename(t['item'])+'>'
    if k=='enum':return ' | '.join(map(str,t['values']))
    if k=='union':return ' | '.join(map(typename,t['options']))
    if k=='int_min':return 'Int ≥ '+str(t['minimum'])
    return k
def diagram(nodes,edges,kinds=None):
    if not nodes:return ''
    # Breadth-first ranks keep branches visible and route back edges outside the nodes.
    names=list(nodes);adj=defaultdict(list)
    for a,b,label in edges:
        if a in nodes and b in nodes:adj[a].append(b)
    rank={};q=deque([(names[0],0)])
    while q:
        n,d=q.popleft()
        if n in rank:continue
        rank[n]=d
        q.extend((b,d+1) for b in adj[n])
    for n in names:
        if n not in rank:rank[n]=max(rank.values(),default=-1)+1
    rows=defaultdict(list)
    for n in names:rows[rank[n]].append(n)
    expanded=[]
    for d in sorted(rows):
        for i in range(0,len(rows[d]),3):expanded.append(rows[d][i:i+3])
    w,h,gap,dy=205,60,26,112
    width=max(len(r) for r in expanded)*(w+gap)+80
    height=len(expanded)*dy+25
    xy={}
    for y,row in enumerate(expanded):
        start=(width-(len(row)*w+(len(row)-1)*gap))//2-15
        for j,n in enumerate(row):xy[n]=(start+j*(w+gap),20+y*dy)
    marker='arrow'+str(next(ids))
    out=[f'<svg role="img" aria-label="關係圖" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg"><defs><marker id="{marker}" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0 L8 4 L0 8Z" fill="#65798e"/></marker></defs>']
    for i,(a,b,label) in enumerate(edges):
        if a not in xy or b not in xy:continue
        x,y=xy[a];u,v=xy[b]
        if v>y:
            x+=w/2;u+=w/2;y+=h;mid=(y+v)/2
            path=f'M{x} {y} V{mid} H{u} V{v}'
            tx,ty=(x+u)/2,mid-4
        else:
            x+=w;u+=w;y+=h/2;v+=h/2
            lane=width-8-(i%4)*7
            path=f'M{x} {y} H{lane} V{v} H{u}'
            tx,ty=lane-4,(y+v)/2
        out.append(f'<path d="{path}" fill="none" stroke="#65798e" stroke-width="1.5" marker-end="url(#{marker})"/>')
        if label:out.append(f'<text x="{tx}" y="{ty}" text-anchor="middle" class="edge">{esc(label)}</text>')
    for n,(x,y) in xy.items():
        label=nodes[n]
        words=[label[i:i+26] for i in range(0,len(label),26)][:2]
        kind=(kinds or {}).get(n)
        if kind=='decision':
            out.append(f'<path d="M{x} {y+h/2} L{x+w/2} {y-14} L{x+w} {y+h/2} L{x+w/2} {y+h+14} Z" fill="#fff3d8" stroke="#a67b31"/>')
        else:
            out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{28 if kind=="end" else 8}" fill="#eef4fb" stroke="#7894b1"/>')
        for j,line in enumerate(words):
            out.append(f'<text x="{x+w/2}" y="{y+25+j*17}" text-anchor="middle" class="node">{esc(line)}</text>')
    return '<div class="diagram">'+''.join(out)+'</svg></div>'
def table(headers,rows):
    return '<div class="table"><table><thead><tr>'+''.join('<th>'+esc(h)+'</th>' for h in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+str(c)+'</td>' for c in row)+'</tr>' for row in rows)+'</tbody></table></div>'
def flow_view(flow):
    ns={n['id']:n for n in flow['steps']}
    order=[flow['entry']]+[n for n in ns if n!=flow['entry']]
    nodes={k:k+' · '+ns[k].get('name',ns[k]['kind']) for k in order};edges=[]
    for k,n in ns.items():
        if 'next' in n:edges.append((k,n['next'],''))
        edges += [(k,v,b) for b,v in n.get('branches',{}).items()]
        edges += [(k,n[f],f) for f in ('success','failure') if f in n]
    rows=[]
    for k in order:
        n=ns[k];nexts=[b+' → '+v for a,v,b in edges if a==k]
        detail=n.get('description','')
        if n.get('sources'):detail+=' 來源 '+', '.join(n['sources'])
        if n.get('allowed'):detail+=' 可呼叫 '+', '.join(n['allowed'])
        if 'result' in n:detail+=' '+n['result']
        rows.append((esc(k),esc(n['kind']),esc(n.get('name','')),esc(' / '.join(nexts)),esc(detail)))
    return diagram(nodes,edges,{k:n['kind'] for k,n in ns.items()})+table(['節點','種類','名稱','後續','說明'],rows)
def class_view(mod,types,labels):
    entities=list(mod['entities'])
    for r in mod['relations'].values():
        for t in (r['source'],r['target']):
            if t not in entities:entities.append(t)
    if not entities:return ''
    positions={};boxes=[];y=20
    for t in entities:
        d=types[t];fields=d.get('fields',{}) if isinstance(d,dict) else {}
        h=42+22*len(fields);positions[t]=(20,y,h)
        title=labels.get(t,t)+' · '+t if labels.get(t,t)!=t else t
        boxes.append(f'<rect x="20" y="{y}" width="330" height="{h}" rx="2" fill="white" stroke="#607d99"/>')
        boxes.append(f'<rect x="20" y="{y}" width="330" height="32" fill="#e5eff9" stroke="#607d99"/>')
        boxes.append(f'<text x="185" y="{y+21}" text-anchor="middle" class="node">{esc(title)}</text>')
        for i,(k,f) in enumerate(fields.items()):
            text=k+' : '+typename(f['type'])+(' [0..1]' if f['optional'] else '')
            boxes.append(f'<text x="30" y="{y+49+i*22}" class="node">{esc(text[:52])}</text>')
        y+=h+28
    width=400+max(1,len(mod['relations']))*32
    lines=[]
    def card(r,side):return str(r[side+'_min'])+'..'+str(r[side+'_max'] if r[side+'_max'] is not None else '*')
    for i,(key,r) in enumerate(mod['relations'].items()):
        _,a,ah=positions[r['source']];_,b,bh=positions[r['target']]
        a+=ah/2;b+=bh/2
        if r['source']==r['target']:a-=12;b+=12
        lane=382+i*32
        lines.append(f'<path d="M350 {a} H{lane} V{b} H350" fill="none" stroke="#607d99" stroke-width="1.5"/>')
        lines.append(f'<text x="355" y="{a-5}" class="edge">{esc(card(r,"source"))}</text>')
        lines.append(f'<text x="355" y="{b-5}" class="edge">{esc(card(r,"target"))}</text>')
        lines.append(f'<text x="{lane+4}" y="{(a+b)/2}" class="edge">{esc(key)}</text>')
    return f'<div class="diagram"><svg role="img" aria-label="類別與關係" viewBox="0 0 {width} {y}" xmlns="http://www.w3.org/2000/svg">'+''.join(lines+boxes)+'</svg></div>'
def expression(n):
    k=n['kind']
    if k=='lit':return json.dumps(n['value'],ensure_ascii=False)
    if k=='var':return n['name']
    if k=='arguments':return ', '.join(expression(x) for x in n['items'])
    if k=='let':return 'let '+n['name']+' = '+expression(n['value'])+' in '+expression(n['body'])
    if k=='if':return 'if '+expression(n['test'])+' then '+expression(n['then'])+' else '+expression(n['else'])
    return ('primitive ' if k=='prim' else '')+expression(n['name'])+'('+expression(n['args'])+')'
def render(m):
    modules=m['modules'];types=m['types'];parts=[]
    labels={k:v for mod in modules.values() for k,v in mod['labels'].items()}
    edges=[(n,p,'依賴') for n,v in modules.items() for p in v['parents']]
    nav=' · '.join(link(n) for n in modules)
    parts.append('<h1>'+esc(m['name'])+' 系統模型</h1><p>模組、型別與行為由同一份模型產生。</p><nav>'+nav+'</nav><h2>模組關係</h2>')
    parts.append(diagram({n:n for n in modules},edges))
    parts.append(table(['模組','依賴','定義'],[(link(n),esc(', '.join(v['parents']) or '—'),esc(', '.join(v['entities']) or '—')) for n,v in modules.items()]))
    for name,mod in modules.items():
        parts.append('<section id="'+anchor(name)+'"><h2>'+esc(name)+'</h2>')
        if mod['entities']:parts.append(class_view(mod,types,labels))
        for t in mod['elements']:
            d=types[t]
            if isinstance(d,dict) and d.get('kind')=='record':
                rows=[(esc(k),esc(typename(f['type'])), '選填' if f['optional'] else '必要') for k,f in d['fields'].items()]
                parts.append('<details '+('open' if t in mod['entities'] else '')+'><summary>'+esc(labels.get(t,t)+' · '+t if labels.get(t,t)!=t else t)+'</summary>'+table(['屬性','型別','要求'],rows)+'</details>')
            else:parts.append('<p><strong>'+esc(t)+'</strong> · '+esc(typename(d))+'</p>')
        if mod['relations']:
            rows=[(esc(k),esc(r['source']),esc(r['target']),esc(str(r['source_min'])+'..'+str(r['source_max'] if r['source_max'] is not None else '*')),esc(str(r['target_min'])+'..'+str(r['target_max'] if r['target_max'] is not None else '*'))) for k,r in mod['relations'].items()]
            parts.append('<h3>關係</h3>'+table(['關係','來源','目標','來源數量','目標數量'],rows))
        if mod['procedures']:
            parts.append('<h3>工作方法</h3>')
            for k,v in mod['procedures'].items():
                parts.append('<details><summary>'+esc(k)+'</summary><p>'+esc(v['purpose'])+'</p><ol>'+''.join('<li>'+esc(s)+'</li>' for s in v['steps'])+'</ol></details>')
        parts.append('<h3>行為</h3>')
        for ident,o in mod['operations'].items():
            inputs=', '.join(k+' '+typename(t) for k,t in o['inputs'].items())
            parts.append('<details><summary>'+esc(ident+' · '+o['name'])+'</summary><p>'+esc(o['description'])+'</p><p><strong>輸入</strong> '+esc(inputs or '—')+'</p>')
            parts.append('<p><strong>輸出</strong> '+esc(typename(o['result']))+'</p>')
            if o['flow']:parts.append(flow_view(o['flow']))
            parts.append('<p>執行定義 '+link('function-'+o['function'])+'</p>')
            parts.append('</details>')
        if mod['invariants']:parts.append('<p><strong>全域限制</strong> '+esc(', '.join(mod['invariants']))+'</p>')
        parts.append('<h3>執行定義</h3>')
        for f in mod['functions']:
            fn=m['functions'][f]
            parts.append('<details id="'+anchor('function-'+f)+'"><summary>'+esc(f+'('+', '.join(fn['params'])+')')+'</summary><pre>'+esc(expression(fn['body']))+'</pre></details>')
        parts.append('</section>')
    css='''body{font:16px/1.65 system-ui,"Noto Sans TC",sans-serif;color:#203248;background:#f6f8fb;margin:0}main{max-width:1080px;margin:auto;padding:24px}h1,h2,h3{line-height:1.3}section{background:white;padding:20px;margin:24px 0;border:1px solid #dce4ee;border-radius:12px}nav{position:sticky;top:0;background:#f6f8fb;padding:12px;z-index:2}a{color:#175ca0}details{border:1px solid #dce4ee;border-radius:8px;padding:10px 14px;margin:10px 0;background:white}summary{cursor:pointer;font-weight:650}.table,.diagram{overflow:auto;margin:12px 0}table{border-collapse:collapse;width:100%;font-size:14px}td,th{text-align:left;vertical-align:top;padding:8px;border-bottom:1px solid #dce4ee}th{background:#edf2f7}svg{display:block;min-width:520px;max-width:100%;height:auto}.node{font:13px system-ui;fill:#203248}.edge{font:11px system-ui;fill:#40566e;paint-order:stroke;stroke:white;stroke-width:3px;stroke-linejoin:round}section{scroll-margin-top:65px}'''
    return '<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>系統模型閱讀視圖</title><style>'+css+'</style><main>'+''.join(parts)+'</main></html>'
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--model',type=Path,default=HERE/'model.json');p.add_argument('--out',type=Path,default=HERE/'reader.html');a=p.parse_args()
    a.out.write_text(render(json.loads(a.model.read_text())))
