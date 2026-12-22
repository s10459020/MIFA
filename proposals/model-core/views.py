"""PlantUML views generated from the same declarations used by Engine."""
import re

def quote(s):
    return str(s).replace('\\','\\\\').replace('"','\\"').replace('\n',' ')

def package_view(engine):
    names=list(engine.modules)
    ids={n:'p'+str(i) for i,n in enumerate(names)}
    lines=['@startuml']
    lines += [f'package "{quote(n)}" as {ids[n]} {{}}' for n in names]
    lines += [f'{ids[a]} ..> {ids[b]}' for a,b in sorted(engine.dependencies)]
    return '\n'.join(lines+['@enduml'])

def class_view(engine, module):
    definitions=engine.modules[module]['types']
    ids={module+'::'+name:'c'+str(i) for i,name in enumerate(definitions)}
    lines=['@startuml']
    links=[]
    for name,t in definitions.items():
        ident=ids[module+'::'+name]
        lines.append(f'class "{quote(name)}" as {ident} {{')
        for key,p in t['properties'].items():
            typ=p['type']
            match=re.fullmatch(r'(List|Map)<(.+)>',typ)
            target=match[2] if match else typ
            try:
                owner,n,_=engine.resolve(target,'types',module,False)
            except ValueError:
                owner=n=None
            full=owner+'::'+n if owner else None
            if full in ids:
                mult='0..*' if match else ('0..1' if p.get('optional') else '1')
                vis='+' if p['visibility']=='public' else '-'
                links.append(f'{ident} --> "{mult}" {ids[full]} : {vis}{quote(key)}')
            else:
                vis='+' if p['visibility']=='public' else '-'
                lines.append(f'  {vis}{quote(key)} : {quote(typ)}')
        lines.append('}')
    return '\n'.join(lines+links+['@enduml'])

def expression(e):
    kind=e.get('kind')
    if kind=='literal': return str(e.get('value'))
    if kind=='ref': return e.get('name','?')
    if kind=='get' and e.get('args'): return expression(e['args'][0])+'.'+e.get('name','?')
    return e.get('name',kind or '?')+'('+', '.join(expression(x) for x in e.get('args',[]))+')'

def activity_view(engine, ref, caller):
    _,_,b=engine.resolve(ref,'behaviors',caller,False)
    nodes=b['nodes']
    lines=['@startuml','start']
    def walk(key, path):
        if key in path:
            raise ValueError('cyclic activity requires a loop view')
        n=nodes[key]; kind=n['kind']; path=path|{key}
        if kind=='decision':
            lines.append('if ("'+quote(expression(n['value']))+'") then (true)')
            walk(n['yes'],path)
            lines.append('else (false)')
            walk(n['no'],path)
            lines.append('endif')
        elif kind=='return':
            lines.extend([':return'+(' '+quote(expression(n['value'])) if 'value' in n else '')+';','stop'])
        else:
            label=kind
            if kind=='call': label+=' '+n['behavior']
            elif kind=='set': label+=' '+expression(n['target'])
            elif kind=='create': label+=' '+n['type']
            lines.append(':'+quote(label)+';')
            walk(n['next'],path)
    walk(b['entry'],set())
    return '\n'.join(lines+['@enduml'])
