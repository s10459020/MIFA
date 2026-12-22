"""Generate Mermaid views from the structural model and its bindings."""
from self_check import load, definitions, split_type

def structure(meta):
    defs=definitions(meta)
    lines=['classDiagram']
    def ident(t): return t.replace('::','_')
    for name,t in sorted(defs.items()):
        lines.append('    class '+ident(name)+' {')
        for field,spec in t['fields'].items():
            container,item=split_type(spec['type'])
            if item not in defs:
                label=(container+'~'+item+'~') if container else item
                lines.append('        +'+label+' '+field)
        lines.append('    }')
    for name,t in sorted(defs.items()):
        for field,spec in t['fields'].items():
            container,item=split_type(spec['type'])
            if item in defs:
                mult='*' if container else ('0..1' if spec.get('optional') else '1')
                lines.append('    '+ident(name)+' "1" *-- "'+mult+'" '+ident(item)+' : '+field)
    return '\n'.join(lines)

def composition(model):
    lines=['classDiagram']
    for name in model['modules']: lines.append('    class '+name)
    for b in model['bindings']:
        lines.append('    '+b['consumer']+' ..> '+b['provider']+' : '+b['requires'])
    return '\n'.join(lines)

if __name__=='__main__':
    print(structure(load('self-model.json')))
    print()
    print(composition(load('formation-model.json')))
