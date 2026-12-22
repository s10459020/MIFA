"""Generate a GitHub-readable view from any model with the catalog schema."""
import json
from pathlib import Path
from render import typename,expression
HERE=Path(__file__).parent
def esc(x):return str(x).replace('|','\\|').replace('\n',' ')
def quote(x):return str(x).replace('&','&amp;').replace('"','&quot;').replace('\n',' ')
def card(r,s):return str(r[s+'_min'])+'..'+str(r[s+'_max'] if r[s+'_max'] is not None else '*')
def render(m):
    modules=m['modules'];types=m['types'];lines=['# '+m['name']+' 系統模型','',
      '由模型的模組、型別及行為定義產生。','', '## 模組依賴','', '```mermaid','flowchart TD']
    ids={n:'M'+str(i) for i,n in enumerate(modules)}
    for n,i in ids.items():lines.append(f'    {i}["{quote(n)}"]')
    for n,mod in modules.items():
        for p in mod['parents']:lines.append(f'    {ids[n]} -.-> {ids[p]}')
    lines+=['```','']
    labels={k:v for mod in modules.values() for k,v in mod['labels'].items()}
    for name,mod in modules.items():
        lines+=['## '+name,'']
        if mod['entities']:
            ents=list(mod['entities'])
            for r in mod['relations'].values():
                for t in (r['source'],r['target']):
                    if t not in ents:ents.append(t)
            lines+=['```mermaid','classDiagram']
            for t in ents:
                lines.append(f'    class {t}["{quote(labels.get(t,t))} · {t}"]')
                lines.append(f'    class {t} {{')
                for k,f in types[t]['fields'].items():
                    typ=typename(f['type']).replace('<','~').replace('>','~').replace(' | ','_or_').replace(' ','_')
                    lines.append(f'        {typ} {k}')
                lines.append('    }')
            for r,rel in mod['relations'].items():
                lines.append(f'    {rel["source"]} "{card(rel,"source")}" -- "{card(rel,"target")}" {rel["target"]} : {r}')
            lines+=['```','']
        lines+=['### 型別','', '| 定義 | 結構 |','|---|---|']
        for t in mod['elements']:
            d=types[t]
            shape=', '.join(k+' '+typename(v['type'])+(' ?' if v['optional'] else '') for k,v in d['fields'].items()) if isinstance(d,dict) and d['kind']=='record' else typename(d)
            lines.append('| '+esc(labels.get(t,t)+' · '+t)+' | '+esc(shape)+' |')
        if mod['procedures']:
            lines+=['','### 工作方法','']
            for k,v in mod['procedures'].items():
                lines+=['#### '+k,'',v['purpose'],'']+[str(i)+'. '+s for i,s in enumerate(v['steps'],1)]+['']
        lines+=['','### 行為','','| 操作 | 輸入 | 輸出 | 說明 |','|---|---|---|---|']
        for key,o in mod['operations'].items():
            inp=', '.join(k+' '+typename(t) for k,t in o['inputs'].items())
            lines.append('| '+esc(key+' · '+o['name'])+' | '+esc(inp)+' | '+esc(typename(o['result']))+' | '+esc(o['description'])+' |')
        lines.append('')
        for key,o in mod['operations'].items():
            flow=o['flow']
            if not flow:continue
            lines+=['#### '+key+' · '+o['name'],'','```mermaid','flowchart TD']
            nodes={n['id']:n for n in flow['steps']}
            for ident,n in nodes.items():
                label=quote(ident+' · '+n.get('name',n['kind']))
                shape='{"'+label+'"}' if n['kind']=='decision' else '(["'+label+'"])' if n['kind']=='end' else '["'+label+'"]'
                lines.append('    '+ident+shape)
            for ident,n in nodes.items():
                if 'next' in n:lines.append(f'    {ident} --> {n["next"]}')
                for b,target in n.get('branches',{}).items():lines.append(f'    {ident} -->|{quote(b)}| {target}')
                for b in ('success','failure'):
                    if b in n:lines.append(f'    {ident} -->|{b}| {n[b]}')
            lines+=['```','']
            for ident,n in nodes.items():
                lines.append('- **'+ident+'** '+n.get('description',n.get('name',''))+
                    (' · 來源 '+', '.join(n['sources']) if n.get('sources') else '')+
                    (' · 可呼叫 '+', '.join(n['allowed']) if n.get('allowed') else ''))
            lines.append('')
        lines+=['<details>','<summary>執行定義</summary>','']
        for f in mod['functions']:
            fn=m['functions'][f]
            lines+=['<details>','<summary>'+f+'('+', '.join(fn['params'])+')</summary>','',
                    '```text',expression(fn['body']),'```','','</details>','']
        lines+=['</details>','']
    return '\n'.join(lines)+'\n'
if __name__=='__main__':
    (HERE/'VIEW.md').write_text(render(json.loads((HERE/'model.json').read_text())))
