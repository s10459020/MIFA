"""Execute the structural formation fixture via the finite research engine."""
from self_check import load, check_model, Invalid
from integrated import Engine

def compile_model(model,meta,profile):
    check_model(model,meta)
    contracts={}
    modules={}
    def domain(t):
        if t not in profile['domains']: raise Invalid('missing finite domain '+t)
        return list(profile['domains'][t])
    for name,m in model['modules'].items():
        for local,c in m.get('contracts',{}).items():
            out={'state':{k:domain(t) for k,t in c.get('state',{}).items()},'operations':{},'protocol':None}
            for op,s in c['operations'].items():
                out['operations'][op]={'inputs':{k:domain(t) for k,t in s['inputs'].items()},
                    'result':domain(s['result']),'pre':s.get('pre','True'),'post':s.get('post','True')}
            if 'protocol' in c:
                p=c['protocol']
                out['protocol']={'initial':p['initial'],'transitions':[
                    [t['source'],t['operation'],t['target']] for t in p['transitions']]}
            contracts[name+'::'+local]=out
        bodies={}
        for n,b in m.get('behaviors',{}).items():
            steps=[]
            for s in b['steps']:
                if s['kind']=='set': steps.append({'set':s['target'],'value':s['value']})
                elif s['kind']=='call':
                    steps.append({'call':s['target'],'args':s.get('args',{}),'bind':s['bind']})
                elif s['kind']=='return': steps.append({'return':s['value']})
                else: raise Invalid('unknown step')
            bodies[n]=steps
        modules[name]={'provides':{p:{'contract':v['contract'],'view':v.get('view',{})} for p,v in m.get('provides',{}).items()},'requires':m.get('requires',{}),
                       'initial':profile['initial'][name],'bodies':bodies}
    bindings=[[b['consumer'],b['requires'],b['provider'],b['provides']] for b in model['bindings']]
    return Engine({'contracts':contracts,'modules':modules,'bindings':bindings})

def example():
    return compile_model(load('formation-model.json'),load('self-model.json'),load('execution-profile.json'))

if __name__=='__main__':
    e=example()
    print('result:',e.run('Order','order','buy',{'qty':1}))
    print('state:',e.state)
    print('trace:',e.trace)
