"""Render the selected static calls in the semantic model as Mermaid."""
import json
from pathlib import Path

def view():
    defs=json.loads(Path(__file__).with_name('semantics.json').read_text())
    selected=['execute','valid_model','invoke','steps','required','eval','advance']
    def calls(node):
        if isinstance(node,dict):
            if node.get('kind')=='call':
                n=node.get('name',{})
                if n.get('kind')=='lit' and isinstance(n.get('value'),str): yield n['value']
            for value in node.values(): yield from calls(value)
        elif isinstance(node,list):
            for value in node: yield from calls(value)
    lines=['flowchart TD']
    for name in selected: lines.append('    '+name+'["'+name+'"]')
    for name in selected:
        for target in sorted(set(calls(defs[name]['body'])) & set(selected)):
            lines.append('    '+name+' --> '+target)
    return '\n'.join(lines)

if __name__=='__main__': print(view())
