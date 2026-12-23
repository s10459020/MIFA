"""Reference implementation of the YAML candidate. Delegated operations require explicit host capabilities."""
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
import re
import json
import yaml
from jsonschema import Draft202012Validator

class Invalid(ValueError): pass
class Formation(Invalid): pass
class Execution(Invalid): pass
class Limit(Execution): pass

def need(ok, message, error=Invalid):
    if not ok: raise error(message)

class Loader(yaml.SafeLoader): pass
# Resolve the candidate's JSON scalar subset without YAML 1.1 implicit conversions.
Loader.yaml_implicit_resolvers = {}
Loader.add_implicit_resolver('tag:yaml.org,2002:bool', re.compile(r'^(true|false)$'), list('tf'))
Loader.add_implicit_resolver('tag:yaml.org,2002:int', re.compile(r'^-?(0|[1-9][0-9]*)$'), list('-0123456789'))
Loader.add_implicit_resolver('tag:yaml.org,2002:null', re.compile(r'^null$'), ['n'])
def mapping(loader, node, deep=False):
    result = {}
    for k,v in node.value:
        key = loader.construct_object(k, deep=deep)
        need(type(key) is str and key not in result, 'duplicate or non-string key')
        result[key] = loader.construct_object(v, deep=deep)
    return result
Loader.add_constructor('tag:yaml.org,2002:map', mapping)
def load(path):
    return loads(Path(path).read_text(encoding='utf-8'))
def loads(text):
    need(not any(isinstance(t, (yaml.tokens.AnchorToken,yaml.tokens.AliasToken,yaml.tokens.TagToken))
                 for t in yaml.scan(text)), 'YAML anchors, aliases and explicit tags are unsupported')
    data = yaml.load(text, Loader=Loader)
    def plain(x):
        if type(x) is dict:
            for k,v in x.items(): need(type(k) is str,'key'); plain(v)
        elif type(x) is list:
            for v in x: plain(v)
        else: need(type(x) in (str,int,bool,type(None)), 'non-JSON scalar')
    plain(data)
    return data

NAME = re.compile(r'[A-Za-z_][A-Za-z_0-9]*\Z')
PATH = re.compile(r'[A-Za-z_][A-Za-z_0-9]*\.[A-Za-z_][A-Za-z_0-9]*\Z')
PRIM = {'Text','Int','Bool','Null'}
def split_type(t):
    need(type(t) is str, 'type token')
    for prefix in ('List','Map'):
        if t.startswith(prefix+'<') and t.endswith('>'):
            return prefix, t[len(prefix)+1:-1]
    if t in PRIM: return 'primitive',t
    need(PATH.fullmatch(t), 'invalid type '+t)
    return 'named',t

@dataclass
class Entry:
    origin: str
    value: dict
    prior: set = field(default_factory=set)
    values: dict = field(default_factory=dict)

@dataclass
class Snapshot:
    name: str
    types: dict
    functions: dict

class Engine:
    def __init__(self, schema, rules, modules):
        self.validator = Draft202012Validator(schema)
        self.validator.check_schema(schema)
        self.validate(rules,'rules')
        self.rules = deepcopy(rules)
        self.modules, self.snapshots = {}, {}
        for m in modules:
            self.validate(m,'module')
            n=m['name']
            need(NAME.fullmatch(n) and n not in self.modules,'duplicate or invalid module '+n,Formation)
            for group in ('types','functions'):
                for path in m[group]: need(PATH.fullmatch(path),'invalid member '+path,Formation)
            self.modules[n]=deepcopy(m)
    def validate(self, doc, kind):
        # Validate a document against a definition in the single schema.
        v=Draft202012Validator({'$ref':'#/$defs/'+kind,'$defs':self.validator.schema['$defs']})
        errors=list(v.iter_errors(doc))
        need(not errors, 'schema '+kind+': '+(errors[0].message[:120] if errors else ''))
    def form(self, selected, visiting=()):
        need(selected in self.modules,'missing module '+selected,Formation)
        need(selected not in visiting,'source cycle '+selected,Formation)
        if selected in self.snapshots: return self.snapshots[selected]
        m=self.modules[selected]
        parents=[self.form(n,visiting+(selected,)) for n in sorted(m['extends'])]
        types, funcs, candidates = {}, {}, {}
        for p in parents:
            for path,entry in p.types.items():
                if path not in types: types[path]=deepcopy(entry); continue
                old=types[path]
                need(old.origin==entry.origin,'type conflict '+path,Formation)
                if old.value['kind']=='enum':
                    for value,origin in entry.values.items():
                        need(value not in old.values or old.values[value]==origin,'enum conflict '+path,Formation)
                        old.values[value]=origin
                    old.value['values']=sorted(old.values)
                else: need(old.value==entry.value,'type conflict '+path,Formation)
            for path,e in p.functions.items(): candidates.setdefault(path,{})[e.origin]=deepcopy(e)
        for path,decl in m['types'].items():
            if path in types:
                e=types[path]
                need(e.value['kind']=='enum' and e.value['open'] and decl['kind']=='enum_extension',
                     'duplicate type '+path,Formation)
                for v in decl['values']:
                    need(v not in e.values,'duplicate enum value '+path,Formation)
                    e.values[v]=selected
                e.value['values']=sorted(e.values)
            else:
                need(decl['kind']!='enum_extension','missing enum '+path,Formation)
                e=Entry(selected,deepcopy(decl))
                if decl['kind']=='enum': e.values=dict.fromkeys(decl['values'],selected)
                types[path]=e
        for path in sorted(set(candidates)|set(m['functions'])):
            cs=candidates.get(path,{})
            dominated=set().union(*(e.prior for e in cs.values()))
            cs={n:e for n,e in cs.items() if n not in dominated}
            if path not in m['functions']:
                need(len(cs)==1,'function conflict '+path,Formation)
                funcs[path]=next(iter(cs.values())); continue
            f=m['functions'][path]
            need(set(f['redefines'])==set(cs),'explicit redefinition required '+path,Formation)
            prior=set(cs)
            for e in cs.values():
                need(all(f[k]==e.value[k] for k in ('inputs','result','requires','ensures')),
                     'incompatible contract '+path,Formation)
                prior.update(e.prior)
            funcs[path]=Entry(selected,deepcopy(f),prior)
        s=Snapshot(selected,types,funcs)
        try: self.check(s)
        except Invalid as e: raise Formation(str(e)) from e
        self.snapshots[selected]=s
        return s
    def typecheck(self,s,t):
        k,v=split_type(t)
        if k in ('List','Map'): self.typecheck(s,v)
        elif k=='named': need(v in s.types,'unknown type '+v)
    def valid(self,s,v,t,depth=0):
        if depth>100: raise Limit('value depth')
        k,n=split_type(t)
        if k=='primitive': return {'Text':type(v) is str,'Int':type(v) is int,
                                   'Bool':type(v) is bool,'Null':v is None}[n]
        if k=='List': return type(v) is list and all(self.valid(s,x,n,depth+1) for x in v)
        if k=='Map': return type(v) is dict and all(type(a) is str and self.valid(s,b,n,depth+1) for a,b in v.items())
        if n not in s.types: return False
        d=s.types[n].value
        if d['kind']=='enum': return type(v) is str and v in d['values']
        if d['kind']=='record':
            return type(v) is dict and set(v)==set(d['fields']) and all(self.valid(s,v[f],t,depth+1) for f,t in d['fields'].items())
        if d['kind']=='union':
            return (type(v) is dict and set(v)=={'tag','value'} and type(v['tag']) is str and
                    v['tag'] in d['variants'] and self.valid(s,v['value'],d['variants'][v['tag']],depth+1))
        return False
    def expr_type(self,s,e,scope):
        k,v=next(iter(e.items()))
        if k=='literal': return 'Null' if v is None else 'Bool' if type(v) is bool else 'Int' if type(v) is int else 'Text'
        if k=='var': need(v in scope,'unknown variable '+v); return scope[v]
        if k=='field':
            t=self.expr_type(s,v[0],scope); d=s.types.get(t)
            need(d and d.value['kind']=='record' and v[1] in d.value['fields'],'unknown field '+v[1])
            return d.value['fields'][v[1]]
        if k in ('record','list','map','variant'):
            t=v['type']
            if k=='list' or k=='map':
                self.typecheck(s,t); xs=v['items']
                for ex in (xs if k=='list' else xs.values()): need(self.expr_type(s,ex,scope)==t,'collection item type')
                return ('List' if k=='list' else 'Map')+'<'+t+'>'
            need(t in s.types,'unknown type '+t); d=s.types[t].value
            if k=='record':
                need(d['kind']=='record' and set(v['fields'])==set(d['fields']),'record fields')
                for f,ex in v['fields'].items(): need(self.expr_type(s,ex,scope)==d['fields'][f],'field type '+f)
            else:
                need(d['kind']=='union' and v['tag'] in d['variants'],'union tag')
                need(self.expr_type(s,v['value'],scope)==d['variants'][v['tag']],'variant type')
            return t
        if k=='enum':
            t,val=v;need(t in s.types and s.types[t].value['kind']=='enum' and val in s.types[t].values,'enum value')
            return t
        if k in ('is','unwrap'):
            t=self.expr_type(s,v[0],scope);d=s.types.get(t)
            need(d and d.value['kind']=='union' and v[1] in d.value['variants'],'union branch')
            return 'Bool' if k=='is' else d.value['variants'][v[1]]
        if k=='call':
            need(v['name'] in s.functions,'unknown function '+v['name'])
            f=s.functions[v['name']].value; need(set(v['args'])==set(f['inputs']),'call arguments')
            for n,x in v['args'].items(): need(self.expr_type(s,x,scope)==f['inputs'][n],'call type '+n)
            return f['result']
        if k=='op':
            op,*xs=v; ts=[self.expr_type(s,x,scope) for x in xs]
            if op in ('add','sub','lt'):
                need(ts==['Int','Int'],'integer operands'); return 'Bool' if op=='lt' else 'Int'
            if op=='eq': need(len(ts)==2 and ts[0]==ts[1],'equality operands');return 'Bool'
            if op in ('and','or'): need(len(ts)>=2 and set(ts)=={'Bool'},'boolean operands');return 'Bool'
            if op=='not': need(ts==['Bool'],'not operand');return 'Bool'
            if op=='len':
                need(len(ts)==1 and (ts[0]=='Text' or split_type(ts[0])[0] in ('List','Map')),'len operand');return 'Int'
            if op=='keys':
                need(len(ts)==1 and split_type(ts[0])[0]=='Map','keys operand');return 'List<Text>'
            if op in ('has','at','put'):
                need(len(ts)==(3 if op=='put' else 2) and split_type(ts[0])[0]=='Map' and ts[1]=='Text','map operands')
                item=split_type(ts[0])[1]
                if op=='put': need(ts[2]==item,'put value type');return ts[0]
                return 'Bool' if op=='has' else item
            if op=='append':
                need(len(ts)==2 and split_type(ts[0])==('List',ts[1]),'append operands');return ts[0]
            if op=='index':
                need(len(ts)==2 and split_type(ts[0])[0]=='List' and ts[1]=='Int','index operands');return split_type(ts[0])[1]
            raise Invalid('unknown operator '+op)
        raise Invalid('unknown expression '+k)
    def block_type(self,s,body,scope,result):
        scope=dict(scope); ended=False
        for stmt in body:
            need(not ended,'unreachable statement');k,v=next(iter(stmt.items()))
            if k=='let':
                n,ex=v;need(NAME.fullmatch(n) and n not in scope,'duplicate or invalid local '+n)
                scope[n]=self.expr_type(s,ex,scope)
            elif k=='return':
                need(self.expr_type(s,v,scope)==result,'return type');ended=True
            elif k=='perform':
                n=v['bind'];need(NAME.fullmatch(n) and n not in scope,'duplicate or invalid local '+n)
                need(PATH.fullmatch(v['capability']),'capability name')
                t=s.types.get(v['result'])
                need(t and t.value['kind']=='union' and set(t.value['variants'])=={'done','failed','unknown'}
                     and t.value['variants']['failed']=='Text' and t.value['variants']['unknown']=='Text',
                     'perform result must be a done/failed/unknown union')
                for arg in v['args'].values(): self.expr_type(s,arg,scope)
                scope[n]=v['result']
            elif k=='verify':
                n=v['bind'];need(NAME.fullmatch(n) and n not in scope,'duplicate or invalid local '+n)
                need(PATH.fullmatch(v['capability']),'verifier name')
                need(all(c.strip() for c in v['criteria']),'blank criterion')
                t=s.types.get(v['result'])
                need(t and t.value['kind']=='union' and t.value['variants']=={'pass':'Text','fail':'Text','unknown':'Text'},
                     'verify result must be a pass/fail/unknown text union')
                self.expr_type(s,v['target'],scope)
                for ex in v['context'].values(): self.expr_type(s,ex,scope)
                scope[n]=v['result']
            elif k=='if':
                need(self.expr_type(s,v['condition'],scope)=='Bool','condition type')
                a=self.block_type(s,v['then'],scope,result);b=self.block_type(s,v['else'],scope,result)
                ended=a and b
            else: raise Invalid('statement')
        return ended
    def check(self,s):
        for path,e in s.types.items():
            d=e.value;k=d['kind']
            if k=='record':
                for f,t in d['fields'].items(): need(NAME.fullmatch(f),'field name');self.typecheck(s,t)
            elif k=='union':
                need(d['variants'],'empty union')
                for tag,t in d['variants'].items(): need(NAME.fullmatch(tag),'tag');self.typecheck(s,t)
        for path,e in s.functions.items():
            f=e.value
            for n,t in f['inputs'].items(): need(NAME.fullmatch(n) and n!='result','input name');self.typecheck(s,t)
            self.typecheck(s,f['result'])
        for path,e in s.functions.items():
            f=e.value
            for clause,scope in [('requires',f['inputs']),('ensures',{**f['inputs'],'result':f['result']})]:
                for ex in f[clause]: need(self.expr_type(s,ex,scope)=='Bool','contract type '+path)
            need(self.block_type(s,f['body'],f['inputs'],f['result']),'missing return '+path)
        self.check_contract_effects(s)
    def check_contract_effects(self,s):
        # Conservatively reject contracts that can reach a delegated operation.
        def expr(e):
            k,v=next(iter(e.items()))
            if k=='call': return {v['name']}.union(*(expr(x) for x in v['args'].values()))
            if k=='op': return set().union(*(expr(x) for x in v[1:]))
            if k in ('field','is','unwrap'): return expr(v[0])
            if k=='record': return set().union(*(expr(x) for x in v['fields'].values()))
            if k=='list': return set().union(*(expr(x) for x in v['items']))
            if k=='map': return set().union(*(expr(x) for x in v['items'].values()))
            if k=='variant': return expr(v['value'])
            return set()
        caps=self.capabilities(s)
        effectful={n for n,c in caps.items() if c}
        for name,entry in s.functions.items():
            for clause in entry.value['requires']+entry.value['ensures']:
                need(not (expr(clause)&effectful),'delegated operation in contract '+name)
        # Compare against each direct source's effective system, including
        # inherited functions whose transitive capabilities changed there.
        for source in self.modules[s.name]['extends']:
            parent=self.form(source)
            ceilings=self.capabilities(parent)
            for name in parent.functions:
                need(caps[name] <= ceilings[name], 'inherited capability expansion '+name)
    def capabilities(self,s):
        # Compute the transitive union of named host capabilities.
        def expr(e):
            k,v=next(iter(e.items()))
            if k=='call': return {v['name']}.union(*(expr(x) for x in v['args'].values()))
            if k=='op': return set().union(*(expr(x) for x in v[1:]))
            if k in ('field','is','unwrap'): return expr(v[0])
            if k=='record': return set().union(*(expr(x) for x in v['fields'].values()))
            if k=='list': return set().union(*(expr(x) for x in v['items']))
            if k=='map': return set().union(*(expr(x) for x in v['items'].values()))
            if k=='variant': return expr(v['value'])
            return set()
        def block(body):
            calls=set(); caps=set()
            for stmt in body:
                k,v=next(iter(stmt.items()))
                if k=='perform':
                    caps.add(v['capability'])
                    for x in v['args'].values(): calls.update(expr(x))
                elif k=='verify':
                    caps.add('@verify:'+v['capability'])
                    calls.update(expr(v['target']))
                    for x in v['context'].values(): calls.update(expr(x))
                elif k=='let': calls.update(expr(v[1]))
                elif k=='return': calls.update(expr(v))
                elif k=='if':
                    calls.update(expr(v['condition']))
                    for branch in ('then','else'):
                        c,d=block(v[branch]);calls.update(c);caps.update(d)
            return calls,caps
        graph={}; caps={}
        for name,entry in s.functions.items():
            calls,local=block(entry.value['body']);graph[name]=calls;caps[name]=local
        while True:
            updated={n:caps[n].union(*(caps[c] for c in calls)) for n,calls in graph.items()}
            if updated==caps: return caps
            caps=updated
    def run(self,selected,path,args,budget=100000,handlers=None,verifiers=None):
        # The host supplies only capabilities granted for this invocation.
        s=self.form(selected);fuel=[budget,dict(handlers or {}),dict(verifiers or {})]
        try:return self._call(s,path,deepcopy(args),fuel,0)
        except (KeyError,IndexError,TypeError,RecursionError) as e: raise Execution(str(e)) from e
    def tick(self,fuel,depth):
        fuel[0]-=1
        if fuel[0]<0 or depth>70: raise Limit('execution budget or call depth exhausted')
    def _call(self,s,path,args,fuel,depth):
        self.tick(fuel,depth)
        need(path in s.functions,'unknown function '+path,Execution)
        e=s.functions[path];f=e.value
        # Check every originating contract in its own formed system.
        anchors=[self.form(n) for n in sorted(e.prior|{e.origin})]
        applicable=[]
        for a in anchors:
            af=a.functions[path].value
            in_domain=(set(args)==set(af['inputs']) and
                       all(self.valid(a,args[n],t) for n,t in af['inputs'].items()))
            if a.name!=e.origin and not in_domain: continue
            need(in_domain,'input domain '+path,Execution)
            need(all(self.eval(a,x,args,fuel,depth+1) for x in af['requires']),'precondition '+path,Execution)
            applicable.append(a)
        value=self.block(s,f['body'],dict(args),fuel,depth+1)
        for a in applicable:
            af=a.functions[path].value
            need(self.valid(a,value,af['result']),'result type '+path,Execution)
            need(all(self.eval(a,x,{**args,'result':value},fuel,depth+1) for x in af['ensures']),
                 'postcondition '+path,Execution)
        need(self.valid(s,value,f['result']),'effective result type '+path,Execution)
        return value
    def block(self,s,body,scope,fuel,depth):
        for stmt in body:
            self.tick(fuel,depth);k,v=next(iter(stmt.items()))
            if k=='let': scope[v[0]]=self.eval(s,v[1],scope,fuel,depth)
            elif k=='perform':
                handler=fuel[1].get(v['capability'])
                if handler is None:
                    value={'tag':'failed','value':'capability_denied'}
                else:
                    args={n:self.eval(s,v['args'][n],scope,fuel,depth) for n in sorted(v['args'])}
                    try:
                        value=handler(v['instruction'],deepcopy(args))
                        if not self.valid(s,value,v['result']):
                            value={'tag':'unknown','value':'invalid_host_response'}
                        else: value=deepcopy(value)
                    except Exception:
                        value={'tag':'unknown','value':'host_failure_after_dispatch'}
                scope[v['bind']]=value
            elif k=='verify':
                verifier=fuel[2].get(v['capability'])
                if verifier is None:
                    value={'tag':'unknown','value':'verifier_denied'}
                else:
                    target=self.eval(s,v['target'],scope,fuel,depth)
                    context={n:self.eval(s,v['context'][n],scope,fuel,depth) for n in sorted(v['context'])}
                    request={'target':target,'context':context,'criteria':list(v['criteria'])}
                    try:
                        response=verifier(deepcopy(request))
                        value=self.verify_response(request,response)
                    except Exception:
                        value={'tag':'unknown','value':'verifier_failure'}
                scope[v['bind']]=value
            elif k=='return':return self.eval(s,v,scope,fuel,depth)
            else:
                branch=v['then'] if self.eval(s,v['condition'],scope,fuel,depth) else v['else']
                val=self.block(s,branch,dict(scope),fuel,depth)
                if val is not _END:return val
        return _END
    @staticmethod
    def same_value(a,b):
        # Python considers True == 1. Model values require exact types.
        if type(a) is not type(b): return False
        if type(a) is dict:
            return a.keys()==b.keys() and all(Engine.same_value(a[k],b[k]) for k in a)
        if type(a) is list:
            return len(a)==len(b) and all(Engine.same_value(x,y) for x,y in zip(a,b))
        return a==b
    def verify_response(self,request,response):
        unknown={'tag':'unknown','value':'invalid_or_unbound_evidence'}
        if type(response) is not dict or set(response)!={'target','context','checks'}: return unknown
        if not self.same_value(request['target'],response['target']): return unknown
        if not self.same_value(request['context'],response['context']): return unknown
        checks=response['checks']
        if type(checks) is not list: return unknown
        by_criterion={}
        for item in checks:
            if type(item) is not dict or set(item)!={'criterion','verdict','evidence'}: return unknown
            c,v,ev=item['criterion'],item['verdict'],item['evidence']
            if type(c) is not str or c in by_criterion or c not in request['criteria']: return unknown
            if type(v) is not str or v not in ('pass','fail','unknown'): return unknown
            if type(ev) is not dict or set(ev)!={'reference','finding'}: return unknown
            if any(type(ev[k]) is not str or not ev[k].strip() for k in ev): return unknown
            by_criterion[c]=item
        if set(by_criterion)!=set(request['criteria']): return unknown
        ordered=[by_criterion[c] for c in request['criteria']]
        verdicts={c['verdict'] for c in ordered}
        tag='fail' if 'fail' in verdicts else 'unknown' if 'unknown' in verdicts else 'pass'
        return {'tag':tag,'value':json.dumps(ordered,ensure_ascii=False,sort_keys=True)}
    def eval(self,s,e,scope,fuel,depth):
        self.tick(fuel,depth);k,v=next(iter(e.items()))
        ev=lambda x:self.eval(s,x,scope,fuel,depth)
        if k=='literal':return v
        if k=='var':return scope[v]
        if k=='field':return ev(v[0])[v[1]]
        if k=='enum':return v[1]
        if k=='record':return {n:ev(v['fields'][n]) for n in sorted(v['fields'])}
        if k=='list':return [ev(x) for x in v['items']]
        if k=='map':return {n:ev(v['items'][n]) for n in sorted(v['items'])}
        if k=='variant':return {'tag':v['tag'],'value':ev(v['value'])}
        if k=='is':return ev(v[0])['tag']==v[1]
        if k=='unwrap':
            x=ev(v[0]);need(x['tag']==v[1],'wrong union branch',Execution);return x['value']
        if k=='call':return self._call(s,v['name'],{n:ev(v['args'][n]) for n in sorted(v['args'])},fuel,depth+1)
        op,*args=v
        if op=='and':return all(ev(x) for x in args)
        if op=='or':return any(ev(x) for x in args)
        a=[ev(x) for x in args]
        if op=='add':return a[0]+a[1]
        if op=='sub':return a[0]-a[1]
        if op=='lt':return a[0]<a[1]
        if op=='eq':return a[0]==a[1]
        if op=='not':return not a[0]
        if op=='len':return len(a[0])
        if op=='keys':return sorted(a[0])
        if op=='has':return a[1] in a[0]
        if op=='at':
            need(a[1] in a[0],'missing map key',Execution);return a[0][a[1]]
        if op=='put':return {**a[0],a[1]:a[2]}
        if op=='append':return a[0]+[a[1]]
        if op=='index':
            need(0<=a[1]<len(a[0]),'index out of range',Execution);return a[0][a[1]]
        raise Execution('unknown operator '+op)
_END=object()
