"""Finite, synchronous declarative module experiment. No external effects."""
import ast
import json
import operator
from copy import deepcopy
from itertools import product
from pathlib import Path
from protocol import Protocol, compatible
from simulation import Invalid

BIN = {ast.Add:operator.add, ast.Sub:operator.sub, ast.Mult:operator.mul}
CMP = {ast.Eq:operator.eq, ast.NotEq:operator.ne, ast.Lt:operator.lt,
       ast.LtE:operator.le, ast.Gt:operator.gt, ast.GtE:operator.ge}

def expression(text, env):
    def visit(n):
        if isinstance(n,ast.Constant) and type(n.value) in (int,bool): return n.value
        if isinstance(n,ast.Name) and n.id in env: return env[n.id]
        if isinstance(n,ast.BinOp) and type(n.op) in BIN:
            a,b=visit(n.left),visit(n.right)
            if type(a) is not int or type(b) is not int: raise Invalid('integer operands required')
            return BIN[type(n.op)](a,b)
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.Not):
            return not boolean(visit(n.operand))
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub):
            a=visit(n.operand)
            if type(a) is not int: raise Invalid('integer operand required')
            return -a
        if isinstance(n,ast.BoolOp):
            values=[boolean(visit(v)) for v in n.values]
            return all(values) if isinstance(n.op,ast.And) else any(values)
        if isinstance(n,ast.Compare):
            left=visit(n.left)
            for op,node in zip(n.ops,n.comparators):
                right=visit(node)
                if type(op) not in CMP: raise Invalid('unsupported comparison')
                if not CMP[type(op)](left,right): return False
                left=right
            return True
        raise Invalid('unsupported expression: '+ast.dump(n))
    try: return visit(ast.parse(text,mode='eval').body)
    except (SyntaxError,TypeError,KeyError) as e: raise Invalid('invalid expression') from e

def boolean(value):
    if type(value) is not bool: raise Invalid('boolean required')
    return value

def tuples(domains):
    keys=list(domains)
    for values in product(*(domains[k] for k in keys)):
        yield dict(zip(keys,values))

def env(before,args,after=None,result=None):
    d={**{'before_'+k:v for k,v in before.items()},
       **{'arg_'+k:v for k,v in args.items()}}
    if after is not None: d.update({'after_'+k:v for k,v in after.items()})
    if result is not None: d['result']=result
    return d

def protocol(c):
    p=c.get('protocol')
    if p is None:
        return Protocol('ready',{('ready',op):'ready' for op in c['operations']})
    transitions={}
    for a,op,b in p['transitions']:
        if op not in c['operations'] or (a,op) in transitions: raise Invalid('invalid protocol')
        transitions[a,op]=b
    return Protocol(p['initial'],transitions)

def validate_contract(c):
    def domain(values):
        if not isinstance(values,list) or not values or any(type(v) is not int for v in values):
            raise Invalid('finite integer domain required')
        if len(set(values)) != len(values): raise Invalid('duplicate domain value')
    for values in c['state'].values(): domain(values)
    if not c['operations']: raise Invalid('empty operations')
    protocol(c)
    for op in c['operations'].values():
        for values in op['inputs'].values(): domain(values)
        domain(op['result'])
        reachable=False
        for before in tuples(c['state']):
            for args in tuples(op['inputs']):
                if not boolean(expression(op['pre'],env(before,args))): continue
                reachable=True
                outcomes=[boolean(expression(op['post'],env(before,args,after,result)))
                          for after in tuples(c['state']) for result in op['result']]
                if not any(outcomes): raise Invalid('contract permits no result')
        if not reachable: raise Invalid('unreachable operation precondition')

def compatible_contract(need,offer):
    if need['state'] != offer['state']: return 'state domains differ'
    if not set(need['operations']) <= set(offer['operations']): return 'missing operation'
    for name,n in need['operations'].items():
        o=offer['operations'][name]
        if n['inputs'] != o['inputs'] or n['result'] != o['result']:
            return 'signature differs: '+name
        for state in tuples(need['state']):
            for args in tuples(n['inputs']):
                if not boolean(expression(n['pre'],env(state,args))): continue
                if not boolean(expression(o['pre'],env(state,args))):
                    return 'stronger precondition: '+str((name,state,args))
                found=False
                for after in tuples(offer['state']):
                    for result in o['result']:
                        e=env(state,args,after,result)
                        if boolean(expression(o['post'],e)):
                            found=True
                            if not boolean(expression(n['post'],e)):
                                return 'unexpected outcome: '+str((name,state,args,after,result))
                if not found: return 'no outcome: '+name
    trace=compatible(protocol(need),protocol(offer))
    return 'protocol mismatch: '+str(trace) if trace is not None else None

class Engine:
    def __init__(self, model):
        self.model=deepcopy(model)
        self.contracts=self.model['contracts']
        self.modules=self.model['modules']
        self.bindings={}
        for c in self.contracts.values(): validate_contract(c)
        for name,m in self.modules.items():
            expected={p+'.'+op for p,v in m['provides'].items()
                      for op in self.contracts[v['contract']]['operations']}
            if set(m['bodies']) != expected: raise Invalid('missing or extra implementation')
            for v in m['provides'].values():
                c=self.contracts[v['contract']]
                if set(v['view']) != set(c['state']): raise Invalid('invalid state view')
                self.project(m['initial'],v,c)
        for consumer,port,provider,offered in self.model['bindings']:
            key=(consumer,port)
            if key in self.bindings: raise Invalid('duplicate binding')
            try:
                need=self.contracts[self.modules[consumer]['requires'][port]]
                offer=self.contracts[self.modules[provider]['provides'][offered]['contract']]
            except KeyError as e: raise Invalid('unknown endpoint') from e
            error=compatible_contract(need,offer)
            if error: raise Invalid(error)
            self.bindings[key]=(provider,offered)
        expected={(n,p) for n,m in self.modules.items() for p in m['requires']}
        if expected != set(self.bindings): raise Invalid('unbound requirement')
        self.state={n:deepcopy(m['initial']) for n,m in self.modules.items()}
        self.sessions={(n,p):protocol(self.contracts[v['contract']]).initial
                       for n,m in self.modules.items() for p,v in m['provides'].items()}
        self.required_sessions={(n,p):protocol(self.contracts[c]).initial
                                for n,m in self.modules.items() for p,c in m['requires'].items()}
        self.trace=[]

    @staticmethod
    def project(state,view,c):
        try: result={k:state[v] for k,v in view['view'].items()}
        except KeyError as e: raise Invalid('missing public state') from e
        if any(type(v) is not int or v not in c['state'][k] for k,v in result.items()):
            raise Invalid('public state outside domain')
        return result

    def run(self,module,port,operation,args):
        state=deepcopy(self.state)
        sessions=deepcopy(self.sessions)
        needs=deepcopy(self.required_sessions)
        trace=[]
        def advance(c,current,op):
            t=protocol(c).transitions
            if (current,op) not in t: raise Invalid('operation out of sequence')
            return t[current,op]
        def check_input(c,op,args,before):
            if op not in c['operations']: raise Invalid('unknown operation')
            spec=c['operations'][op]
            if set(args) != set(spec['inputs']): raise Invalid('input names differ')
            if any(type(v) is not int or v not in spec['inputs'][k] for k,v in args.items()):
                raise Invalid('input outside domain')
            if not boolean(expression(spec['pre'],env(before,args))): raise Invalid('precondition')
            return spec
        def check_output(spec,args,before,after,result):
            if type(result) is not int or result not in spec['result']: raise Invalid('result domain')
            if not boolean(expression(spec['post'],env(before,args,after,result))):
                raise Invalid('postcondition')
        def invoke(n,p,op,arguments,depth):
            if depth>32: raise Invalid('call depth exceeded')
            m=self.modules[n]; endpoint=m['provides'][p]
            c=self.contracts[endpoint['contract']]
            before=self.project(state[n],endpoint,c)
            spec=check_input(c,op,arguments,before)
            next_session=advance(c,sessions[n,p],op)
            trace.append((n,p,op))
            variables={'arg_'+k:v for k,v in arguments.items()}
            def evaluate(e):
                return expression(e,{**variables,**{'local_'+k:v for k,v in state[n].items()}})
            for step in m['bodies'][p+'.'+op]:
                if 'set' in step:
                    key=step['set']
                    if key not in state[n]: raise Invalid('unknown local')
                    state[n][key]=evaluate(step['value'])
                elif 'call' in step:
                    req,operation=step['call'].split('.')
                    if req not in m['requires']: raise Invalid('undeclared requirement')
                    required=self.contracts[m['requires'][req]]
                    target,provided= self.bindings[n,req]
                    view=self.modules[target]['provides'][provided]
                    a={k:evaluate(v) for k,v in step['args'].items()}
                    old=self.project(state[target],view,required)
                    rs=check_input(required,operation,a,old)
                    ns=advance(required,needs[n,req],operation)
                    value=invoke(target,provided,operation,a,depth+1)
                    new=self.project(state[target],view,required)
                    check_output(rs,a,old,new,value)
                    needs[n,req]=ns
                    variables['var_'+step['bind']]=value
                elif 'return' in step:
                    result=evaluate(step['return'])
                    after=self.project(state[n],endpoint,c)
                    check_output(spec,arguments,before,after,result)
                    sessions[n,p]=next_session
                    return result
                else: raise Invalid('unknown step')
            raise Invalid('missing return')
        try: result=invoke(module,port,operation,args,0)
        except KeyError as e: raise Invalid('unknown endpoint or variable') from e
        self.state,self.sessions,self.required_sessions,self.trace=state,sessions,needs,trace
        return result

def load(path=Path(__file__).with_name('integrated.json')):
    return Engine(json.loads(Path(path).read_text()))

if __name__=='__main__':
    e=load()
    print('result:',e.run('Order','order','buy',{'qty':1}))
    print('state:',e.state)
    print('trace:',e.trace)
