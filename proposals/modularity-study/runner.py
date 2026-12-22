"""Small declarative adapter for the module composition experiment."""
import json
from pathlib import Path
from simulation import Contract, Module, System, Invalid

def load(path=Path(__file__).with_name('model.json')):
    model=json.loads(Path(path).read_text())
    contracts={n:Contract(n,tuple(c['inputs']),c['output'],c['conditions'])
               for n,c in model['contracts'].items()}
    modules={}
    for name,m in model['modules'].items():
        def compile_body(body):
            def execute(state,args,require):
                variables={}
                def expr(e):
                    if type(e) in (int,str,bool): return e
                    if len(e)!=1: raise Invalid('invalid expression')
                    k,v=next(iter(e.items()))
                    if k=='input': return args[v]
                    if k=='local': return state[v]
                    if k=='variable': return variables[v]
                    if k=='add': return sum(expr(x) for x in v)
                    if k=='multiply':
                        a,b=v
                        return expr(a)*expr(b)
                    raise Invalid('unknown expression')
                for step in body:
                    if 'set' in step:
                        if step['set'] not in state: raise Invalid('unknown local')
                        state[step['set']]=expr(step['value'])
                    elif 'call' in step:
                        variables[step['bind']]=require(step['call'],tuple(expr(e) for e in step['args']))
                    elif 'return' in step: return expr(step['return'])
                    else: raise Invalid('unknown step')
                raise Invalid('missing return')
            return execute
        modules[name]=Module(
            {p:contracts[c] for p,c in m['provides'].items()},
            {p:contracts[c] for p,c in m['requires'].items()},
            {p:compile_body(b) for p,b in m['bodies'].items()},m['initial'])
    bindings=[(b['consumer'],b['requires'],b['provider'],b['provides']) for b in model['bindings']]
    return System(modules,bindings)

if __name__=='__main__':
    s=load()
    print('result:',s.run('Order','quote',(3,)))
    print('state:',s.state)
    print('trace:',s.trace)
