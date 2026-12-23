"""Candidate single-format interpreter. State is supplied by the caller and copied per operation."""
from __future__ import annotations
import ast, copy, hashlib, json, pathlib, re
from dataclasses import dataclass
import yaml

class Invalid(ValueError): pass
class Unknown(Invalid): pass
class Loader(yaml.SafeLoader): pass
def mapping(loader,node):
    out={}
    for k,v in node.value:
        k=loader.construct_object(k)
        if not isinstance(k,str) or k in out: raise Invalid('duplicate or non-text key: '+str(k))
        out[k]=loader.construct_object(v)
    return out
Loader.add_constructor('tag:yaml.org,2002:map',mapping)
def read(path):
    s=path.read_text(encoding='utf-8')
    if any(isinstance(t,(yaml.tokens.AnchorToken,yaml.tokens.AliasToken,yaml.tokens.TagToken)) for t in yaml.scan(s)):
        raise Invalid('YAML tags, anchors and aliases are unsupported')
    return yaml.load(s,Loader=Loader)

@dataclass(frozen=True)
class Ref:
    type:str
    id:str

class State:
    def __init__(self):
        self.rows={}
        self.links=set()
    def row(self,r):
        if not isinstance(r,Ref) or (r.type,r.id) not in self.rows: raise Invalid('missing reference '+str(r))
        return self.rows[r.type,r.id]

def capabilities(functions):
    def visit(name,seen):
        if name in seen:return set()
        if name not in functions:raise Invalid('unknown called function '+name)
        result=set()
        def scan(body):
            for statement in body:
                k,v=next(iter(statement.items()))
                if k in ('perform','verify'):result.add((k,v['capability']))
                elif k=='if':scan(v['then']);scan(v.get('else',[]))
                elif k=='flow':
                    for node in v['steps'].values():
                        kind=node['kind']
                        if kind in ('perform','verify'):result.add((kind,node[kind]['capability']))
                        if kind=='call':
                            for target in node['allowed']:result.update(visit(target,seen|{name}))
        scan(functions[name]['body'])
        return result
    return {name:visit(name,set()) for name in functions}

class Model:
    def __init__(self,directory,selected):
        self.docs={p.stem:read(p) for p in sorted(pathlib.Path(directory).glob('*.yaml'))}
        self.origins={}; snapshots={}; visiting=set()
        groups=('types','functions','relations','invariants')
        def form(m):
            if m in visiting:raise Invalid('source cycle '+m)
            if m in snapshots:return snapshots[m]
            if m not in self.docs:raise Invalid('missing module '+m)
            if not re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*',m):raise Invalid('invalid filename')
            visiting.add(m); d=self.docs[m]
            if not isinstance(d,dict) or set(d)-{'extends','components'}:raise Invalid('module shape')
            parents=d.get('extends',[])
            if not isinstance(parents,list) or len(parents)!=len(set(parents)):raise Invalid('parents')
            result={g:{} for g in groups}; candidates={}
            parent_forms=[]
            for parent in sorted(parents):
                inherited=form(parent)
                parent_forms.append(inherited)
                for g in ('types','relations','invariants'):
                    for key,entry in inherited[g].items():
                        if key not in result[g]:result[g][key]=copy.deepcopy(entry);continue
                        old=result[g][key]
                        if old['origin']!=entry['origin']:raise Invalid('source conflict '+key)
                        if g=='types' and old['data']['kind']=='enum':
                            for value,origin in entry['values'].items():
                                if value in old['values'] and old['values'][value]!=origin:raise Invalid('enum conflict '+key)
                                old['values'][value]=origin
                            old['data']['values']=sorted(old['values'])
                        elif old['data']!=entry['data']:raise Invalid('source conflict '+key)
                for key,entry in inherited['functions'].items():
                    candidates.setdefault(key,{})[entry['origin']]=copy.deepcopy(entry)
            for key,entries in candidates.items():
                superseded=set().union(*(e['supersedes'] for e in entries.values()))
                for origin in superseded:entries.pop(origin,None)
            local={}
            for c,content in d['components'].items():
                if set(content)-set(groups)-{'guidance'}:raise Invalid('component shape')
                for g in ('types','relations','invariants'):
                    for n,v in content.get(g,{}).items():
                        key=c+'.'+n
                        if g=='types' and v.get('kind')=='enum_extension':
                            old=result[g].get(key)
                            if not old or old['data']['kind']!='enum' or not old['data'].get('open'):raise Invalid('closed or missing enum '+key)
                            values=v['values']
                            if len(values)!=len(set(values)) or set(values)&set(old['values']):raise Invalid('duplicate enum value '+key)
                            old['values'].update(dict.fromkeys(values,m));old['data']['values']=sorted(old['values'])
                        else:
                            if key in result[g]:raise Invalid('duplicate '+key)
                            entry={'origin':m,'data':copy.deepcopy(v)}
                            if g=='types' and v.get('kind')=='enum':entry['values']=dict.fromkeys(v['values'],m)
                            result[g][key]=entry
                for n,v in content.get('functions',{}).items():local[c+'.'+n]=v
            for key in set(candidates)|set(local):
                entries=candidates.get(key,{})
                if key not in local:
                    if len(entries)!=1:raise Invalid('function conflict '+key)
                    result['functions'][key]=next(iter(entries.values()));continue
                f=local[key];redefines=f.get('redefines',[])
                if len(redefines)!=len(set(redefines)) or set(redefines)!=set(entries):raise Invalid('explicit redefinition '+key)
                for old in entries.values():
                    for field,default in [('inputs',{}),('result',None),('requires',[]),('ensures',[]),('visibility','public')]:
                        if f.get(field,default)!=old['data'].get(field,default):raise Invalid('incompatible redefinition '+key)
                supersedes=set(entries)
                for old in entries.values():supersedes.update(old['supersedes'])
                result['functions'][key]={'origin':m,'data':copy.deepcopy(f),'supersedes':supersedes}
            caps=capabilities({k:v['data'] for k,v in result['functions'].items()})
            for parent in parent_forms:
                ceiling=capabilities({k:v['data'] for k,v in parent['functions'].items()})
                for key,allowed in ceiling.items():
                    if not caps[key]<=allowed:raise Invalid('inherited capability expansion '+key)
            visiting.remove(m);snapshots[m]=result;return result
        formed=form(selected);self.modules=set(snapshots);self.selected=selected
        for group in groups:
            setattr(self,group,{k:v['data'] for k,v in formed[group].items()})
            for k,v in formed[group].items():self.origins[group,k]=v['origin']
        for t,d in self.types.items():
            if d['kind']=='record':
                for typ in d['fields'].values():self.check_type(typ)
            elif d['kind']=='enum':
                if len(d['values'])!=len(set(d['values'])):raise Invalid('enum '+t)
            elif d['kind']=='union':
                for typ in d['variants']:self.check_type(typ)
            else:raise Invalid('unsupported type '+t)
        for r,d in self.relations.items():
            if d['from'] not in self.types or d['to'] not in self.types:raise Invalid('relation '+r)
        for f,d in self.functions.items():
            for t in d['inputs'].values():self.check_type(t)
            self.check_type(d['result'])
            for e in d.get('requires',[])+d.get('ensures',[]):self.check_expression(e)
            def check_body(body):
              for s in body:
                if len(s)!=1:raise Invalid('statement '+f)
                k,v=next(iter(s.items()))
                if k in ('return','delete'):self.check_expression(v)
                elif k=='let':
                    for e in v.values():self.check_expression(e)
                elif k=='if':
                    self.check_expression(v['condition'])
                    check_body(v['then']);check_body(v.get('else',[]))
                elif k=='create':
                    if v['type'] not in self.types:raise Invalid('create type')
                    for e in v['attrs'].values():self.check_expression(e)
                elif k=='set':
                    for e in v:self.check_expression(e)
                elif k in ('link','unlink'):
                    if v[0] not in self.relations:raise Invalid('relation')
                    for e in v[1:]:self.check_expression(e)
                elif k in ('perform','verify'):
                    self.check_type(v['result'])
                    for e in v.get('args',{}).values():self.check_expression(e)
                    for e in v.get('context',{}).values():self.check_expression(e)
                    if k=='verify':self.check_expression(v['target'])
                elif k!='flow':raise Invalid('statement '+k)
                if 'flow' in s:self.check_flow(s['flow'])
            check_body(d['body'])
        for e in self.invariants.values():self.check_expression(e)
    def check_type(self,t):
        if t.endswith('?'):return self.check_type(t[:-1])
        if t.startswith('List<') and t.endswith('>'):return self.check_type(t[5:-1])
        if t.startswith('Map<') and t.endswith('>'):return self.check_type(t[4:-1])
        if t.startswith('Ref<') and t.endswith('>'):
            if t[4:-1] not in self.types:raise Invalid('unknown ref '+t)
        elif t not in self.types and t not in {'Text','Int','Bool','ID','PositiveInt','Number','Null','Any','FlowResult'}:
            raise Invalid('unknown type '+t)
    def valid(self,v,t,s):
        if t.endswith('?'):return v is None or self.valid(v,t[:-1],s)
        if t.startswith('List<') and t.endswith('>'):return isinstance(v,list) and all(self.valid(x,t[5:-1],s) for x in v)
        if t.startswith('Map<') and t.endswith('>'):return isinstance(v,dict) and all(isinstance(k,str) and self.valid(x,t[4:-1],s) for k,x in v.items())
        if t.startswith('Ref<'):return isinstance(v,Ref) and v.type==t[4:-1] and (v.type,v.id) in s.rows
        if t=='Any':return True
        if t=='Null':return v is None
        if t=='Text':return isinstance(v,str)
        if t=='ID':return isinstance(v,str) and bool(v)
        if t=='Int':return type(v) is int
        if t=='PositiveInt':return type(v) is int and v>=1
        if t=='Number':return type(v) in (int,float)
        if t=='Bool':return type(v) is bool
        if t=='FlowResult':return isinstance(v,str) and v in {'DONE','BLOCKED','UNKNOWN'}
        d=self.types.get(t)
        if not d:return False
        if d['kind']=='enum':return v in d['values']
        if d['kind']=='union':return any(self.valid(v,x,s) for x in d['variants'])
        if not isinstance(v,dict) or set(v)!=set(d['fields']):return False
        return all(self.valid(v[k],ft,s) for k,ft in d['fields'].items())
    def parse(self,e):
        try:return ast.parse(e,mode='eval').body
        except (SyntaxError,TypeError) as ex:raise Invalid('expression '+str(e)) from ex
    def check_expression(self,e):
        n=self.parse(e)
        allowed=(ast.Constant,ast.Name,ast.Load,ast.Attribute,ast.List,ast.BoolOp,ast.And,ast.Or,
                 ast.Compare,ast.Eq,ast.NotEq,ast.GtE,ast.Gt,ast.Lt,ast.LtE,ast.BinOp,
                 ast.Add,ast.Sub,ast.Mult,ast.UnaryOp,ast.Not,ast.Call,ast.keyword)
        funcs={'size','collect','nonblank','incoming_count','all','sum','acyclic','percent','merge'}
        for node in ast.walk(n):
            if not isinstance(node,allowed):raise Invalid('unsupported expression '+e)
            if isinstance(node,ast.Name) and node.id.startswith('_'):raise Invalid('private name')
            if isinstance(node,ast.Attribute) and node.attr.startswith('_'):raise Invalid('private field')
            if isinstance(node,ast.Call):
                if isinstance(node.func,ast.Attribute):
                    name=ast.unparse(node.func)
                    if name not in self.functions or node.args or any(k.arg is None for k in node.keywords):raise Invalid('unsupported function call')
                elif not isinstance(node.func,ast.Name) or node.func.id not in funcs or node.keywords:raise Invalid('unsupported call')
                if isinstance(node.func,ast.Name) and node.func.id in ('all','sum') and len(node.args)==(3 if node.func.id=='all' else 4):
                    p=node.args[-1]
                    if not isinstance(p,ast.Constant) or not isinstance(p.value,str):raise Invalid('predicate')
                    self.check_expression(p.value)
    def evaluate(self,e,env,s):
        def ev(n):
            if isinstance(n,ast.Constant):return n.value
            if isinstance(n,ast.Name):
                if n.id in {'true','false','null'}:return {'true':True,'false':False,'null':None}[n.id]
                if n.id not in env:raise Invalid('unbound '+n.id)
                return env[n.id]
            if isinstance(n,ast.Attribute):
                v=ev(n.value)
                if isinstance(v,Ref):v=s.row(v)
                if not isinstance(v,dict) or n.attr not in v:raise Invalid('missing field '+n.attr)
                return v[n.attr]
            if isinstance(n,ast.List):return [ev(v) for v in n.elts]
            if isinstance(n,ast.BoolOp):
                return all(ev(v) for v in n.values) if isinstance(n.op,ast.And) else any(ev(v) for v in n.values)
            if isinstance(n,ast.Compare) and len(n.ops)==1:
                a,b=ev(n.left),ev(n.comparators[0]);op=n.ops[0]
                if isinstance(op,ast.Eq):return type(a) is type(b) and a==b
                if isinstance(op,ast.NotEq):return type(a) is not type(b) or a!=b
                if isinstance(op,ast.GtE):return a>=b
                if isinstance(op,ast.Gt):return a>b
                if isinstance(op,ast.Lt):return a<b
                if isinstance(op,ast.LtE):return a<=b
            if isinstance(n,ast.BinOp):
                a,b=ev(n.left),ev(n.right)
                if isinstance(n.op,ast.Add):return a+b
                if isinstance(n.op,ast.Sub):return a-b
                if isinstance(n.op,ast.Mult):return a*b
            if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.Not):return not ev(n.operand)
            if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute):
                name=ast.unparse(n.func);f=self.functions.get(name)
                def pure(body):
                    for st in body:
                        k,v=next(iter(st.items()))
                        if k in ('return','let'):continue
                        if k=='if' and pure(v['then']) and pure(v.get('else',[])):continue
                        return False
                    return True
                if not f or f.get('visibility')=='flow' or not pure(f['body']):raise Invalid('expression requires pure function '+name)
                depth=getattr(self,'_depth',0)
                if depth>=100:raise Invalid('call depth')
                self._depth=depth+1
                try:
                    result,_=self.call(name,{k.arg:ev(k.value) for k in n.keywords},s)
                    return result
                finally:self._depth=depth
            if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and not n.keywords:
                name=n.func.id;a=[ev(v) for v in n.args]
                if name=='size':return sum(t==a[0] for t,_ in s.rows)
                if name=='collect':return [Ref(t,i) for t,i in s.rows if t==a[0]]
                if name=='nonblank':return isinstance(a[0],str) and bool(a[0].strip())
                if name=='incoming_count':return sum(r==a[0] and y==a[1] for r,x,y in s.links)
                if name in {'all','sum'}:
                    rel,src=a[:2];items=[y for r,x,y in s.links if r==rel and x==src]
                    pred=a[2] if name=='all' else (a[3] if len(a)>3 else None)
                    if name=='all':return all(self.evaluate(pred,{**env,'item':i},s) is True for i in items)
                    items=[i for i in items if not pred or self.evaluate(pred,{**env,'item':i},s)]
                    return sum(s.row(i)[a[2]] for i in items)
                if name=='acyclic':
                    edges=[(x,y) for r,x,y in s.links if r==a[0]]
                    def walk(x,path):
                        if x in path:return False
                        return all(walk(y,path|{x}) for u,y in edges if u==x)
                    return all(walk(x,set()) for x,y in edges)
                if name=='percent':return None if a[1]==0 else 100*a[0]/a[1]
                if name=='merge':return merge(*a)
            raise Invalid('unsupported expression node '+ast.dump(n))
        return ev(self.parse(e))
    def check_flow(self,f):
        nodes=f['steps']
        if f['entry'] not in nodes:raise Invalid('flow entry')
        for n in nodes.values():
            targets=list(n.get('branches',{}).values())+[n[k] for k in ('next','success','failure') if k in n]
            if any(t not in nodes for t in targets):raise Invalid('flow edge')
            for fn in n.get('allowed',[]):
                if fn not in self.functions:raise Invalid('flow call '+fn)
    def validate_state(self,s):
        for (t,i),row in s.rows.items():
            if t not in self.types or not self.valid(row,t,s):raise Invalid('invalid row '+t+':'+i)
        for r,x,y in s.links:
            d=self.relations[r]
            if x.type!=d['from'] or y.type!=d['to']:raise Invalid('relation endpoints')
            s.row(x);s.row(y)
        for r,d in self.relations.items():
            for side,typ,card in [('to',d['from'],d['to_card']),('from',d['to'],d['from_card'])]:
                lo,hi=card.split('..');lo=int(lo);hi=None if hi=='*' else int(hi)
                for t,i in s.rows:
                    if t!=typ:continue
                    ref=Ref(t,i);n=sum(rr==r and (x if side=='to' else y)==ref for rr,x,y in s.links)
                    if n<lo or hi is not None and n>hi:raise Invalid('cardinality '+r)
        for k,e in self.invariants.items():
            if self.evaluate(e,{},s) is not True:raise Invalid('invariant '+k)
    def call(self,name,args,state,*,flow=False,host=None,grants=frozenset()):
        f=self.functions.get(name)
        if not f or f.get('visibility')=='flow' and not flow:raise Invalid('function not admitted '+name)
        args=dict(args)
        for k,t in f['inputs'].items():
            if k not in args and t.endswith('?'):args[k]=None
        if set(args)!=set(f['inputs']):raise Invalid('input names '+name)
        if any(not self.valid(args[k],t,state) for k,t in f['inputs'].items()):raise Invalid('input type '+name)
        s=copy.deepcopy(state);env={**args,'input':args}
        for e in f.get('requires',[]):
            if self.evaluate(e,env,s) is not True:raise Invalid('precondition '+name+': '+e)
        result=self.block(f['body'],env,s,host,grants)
        if not self.valid(result,f['result'],s):raise Invalid('result type '+name)
        for e in f.get('ensures',[]):
            if self.evaluate(e,{**env,'result':result},s) is not True:raise Invalid('postcondition '+name)
        self.validate_state(s)
        return result,s
    def block(self,body,env,s,host,grants,signal=False):
        for statement in body:
            k,v=next(iter(statement.items()))
            ev=lambda e:self.evaluate(e,env,s)
            if k=='create':
                typ=v['type'];fields=self.types[typ]['fields']
                row={n:ev(e) for n,e in v['attrs'].items()}
                for n,t in fields.items():
                    if n not in row and t.endswith('?'):row[n]=None
                i=row.get('id')
                if not isinstance(i,str) or not i or (typ,i) in s.rows:raise Invalid('duplicate or invalid id')
                s.rows[typ,i]=row;env[v['bind']]=Ref(typ,i)
            elif k=='set':
                target=self.parse(v[0])
                if not isinstance(target,ast.Attribute):raise Invalid('set target')
                r=self.evaluate(ast.unparse(target.value),env,s);s.row(r)[target.attr]=ev(v[1])
            elif k in {'link','unlink'}:
                r,x,y=v[0],ev(v[1]),ev(v[2]);edge=(r,x,y)
                if k=='link':
                    if edge in s.links:raise Invalid('duplicate link')
                    s.links.add(edge)
                else:
                    if edge not in s.links:raise Invalid('missing link')
                    s.links.remove(edge)
            elif k=='let':
                for n,e in v.items():env[n]=ev(e)
            elif k=='if':
                condition=ev(v['condition'])
                if type(condition) is not bool:raise Invalid('condition must be Bool')
                branch=v['then'] if condition else v.get('else',[])
                value,returned=self.block(branch,dict(env),s,host,grants,signal=True)
                if returned:return (value,True) if signal else value
            elif k=='delete':
                ref=ev(v);s.row(ref);del s.rows[ref.type,ref.id]
                s.links={e for e in s.links if ref not in e[1:]}
            elif k in ('perform','verify'):
                capability=v['capability']; tag='unknown'; value='未取得可信結果'
                request=copy.deepcopy(v)
                if k=='verify' and (not v['criteria'] or len(set(v['criteria']))!=len(v['criteria'])):raise Invalid('criteria')
                if capability in grants and host is not None:
                    if k=='perform':request['args']={n:ev(e) for n,e in v['args'].items()}
                    else:
                        request['target']=ev(v['target'])
                        request['context']={n:ev(e) for n,e in v['context'].items()}
                    try:reply=host(k,request,copy.deepcopy(s),copy.deepcopy(env))
                    except Exception:reply=None
                    if k=='perform' and isinstance(reply,dict) and reply.get('tag') in ('done','failed','unknown') and isinstance(reply.get('value'),str):
                        tag,value=reply['tag'],reply['value']
                    if k=='verify' and isinstance(reply,dict) and reply.get('target')==request['target'] and reply.get('context')==request['context']:
                        checks=reply.get('checks',[])
                        if isinstance(checks,list) and len(checks)==len(v['criteria']) and all(valid_check(c,criterion) for c,criterion in zip(checks,v['criteria'])):
                            verdicts=[c['verdict'] for c in checks]
                            tag='fail' if 'fail' in verdicts else 'unknown' if 'unknown' in verdicts else 'pass'
                            value=json.dumps(checks,ensure_ascii=False)
                elif k=='perform' and capability not in grants:tag='failed';value='能力未授權'
                result_value={'tag':tag,'value':value}
                if not self.valid(result_value,v['result'],s):raise Invalid('semantic result type')
                env[v['bind']]=result_value
            elif k=='return':return (ev(v),True) if signal else ev(v)
            elif k=='flow':
                value=self.run_flow(v,env,s,host,grants)
                return (value,True) if signal else value
            else:raise Invalid('statement '+k)
        return (None,False) if signal else None
    def run_flow(self,f,env,s,host,grants):
        if host is None:return 'UNKNOWN'
        node=f['entry'];view=State()
        for _ in range(1000):
            n=f['steps'][node];kind=n['kind']
            if kind=='end':return n['result']
            if kind=='read':
                view=State()
                view.rows={k:copy.deepcopy(v) for k,v in s.rows.items() if k[0] in n['sources']}
                view.links={e for e in s.links if e[0] in n['sources']}
                try:answer=host('read',copy.deepcopy(n),copy.deepcopy(view),copy.deepcopy(env))
                except Exception:return 'UNKNOWN'
                if answer=='unknown':return 'UNKNOWN'
                if 'next' in n:node=n['next'];continue
                if answer not in n.get('branches',{}):return 'UNKNOWN'
                node=n['branches'][answer]
            elif kind=='perform':
                spec=n['perform']
                if spec['capability'] not in grants:return 'BLOCKED'
                try:reply=host('perform',copy.deepcopy(n),copy.deepcopy(view),copy.deepcopy(env))
                except Exception:return 'UNKNOWN'
                if not isinstance(reply,dict) or reply.get('tag')!='done':return 'UNKNOWN'
                answer=reply.get('value')
                if answer not in n['branches']:return 'UNKNOWN'
                env[spec['bind']]=answer
                node=n['branches'][answer]
            elif kind=='verify':
                spec=n['verify']
                if spec['capability'] not in grants:return 'UNKNOWN'
                target=state_digest(view)
                try:reply=host('verify',copy.deepcopy(n),copy.deepcopy(view),copy.deepcopy(env))
                except Exception:return 'UNKNOWN'
                if not isinstance(reply,dict) or reply.get('target')!=target or reply.get('context')!=context_digest(env):return 'UNKNOWN'
                checks=reply.get('checks',[])
                if not isinstance(checks,list) or len(checks)!=len(spec['criteria']):return 'UNKNOWN'
                if not all(valid_check(c,criterion) for c,criterion in zip(checks,spec['criteria'])):return 'UNKNOWN'
                verdicts=[c.get('verdict') for c in checks]
                if any(v not in ('pass','fail','unknown') for v in verdicts):return 'UNKNOWN'
                verdict='fail' if 'fail' in verdicts else 'unknown' if 'unknown' in verdicts else 'pass'
                branch={'pass':'covered','fail':'remaining','unknown':'unknown'}[verdict]
                if branch not in n['branches']:return 'UNKNOWN'
                node=n['branches'][branch]
            elif kind=='call':
                try:choice=host('select',copy.deepcopy(n),copy.deepcopy(view),copy.deepcopy(env))
                except Exception:return 'UNKNOWN'
                if not isinstance(choice,tuple) or len(choice)!=2:return 'UNKNOWN'
                name,args=choice
                if name not in n['allowed']:return 'BLOCKED'
                cond=n.get('conditions',{}).get(name)
                local={**env,**args,'input':args}
                if cond and self.evaluate(cond,local,s) is not True:return 'BLOCKED'
                try:
                    result,new=self.call(name,args,s,flow=True,host=host,grants=grants)
                    s.rows,s.links=new.rows,new.links
                    if self.functions[name]['result']=='FlowResult' and result=='UNKNOWN':return 'UNKNOWN'
                    node=n['failure'] if self.functions[name]['result']=='FlowResult' and result=='BLOCKED' else n['success']
                except Unknown:return 'UNKNOWN'
                except Invalid:node=n['failure']
            else:raise Invalid('flow kind')
        return 'UNKNOWN'

def state_digest(s):
    rows=sorted((t,i,v) for (t,i),v in s.rows.items())
    links=sorted((r,x.type,x.id,y.type,y.id) for r,x,y in s.links)
    return hashlib.sha256(json.dumps([rows,links],sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def valid_check(c,criterion):
    if not isinstance(c,dict) or c.get('criterion')!=criterion or c.get('verdict') not in ('pass','fail','unknown'):return False
    e=c.get('evidence')
    return isinstance(e,dict) and all(isinstance(e.get(k),str) and e[k].strip() for k in ('reference','finding'))

def context_digest(env):
    return hashlib.sha256(json.dumps(env,sort_keys=True,ensure_ascii=False,
        default=lambda x: {'type':x.type,'id':x.id} if isinstance(x,Ref) else str(x)).encode()).hexdigest()

def merge(existing,incoming):
    if existing is None and incoming is None:return None
    try:
        a={} if existing is None else json.loads(existing)
        b={} if incoming is None else json.loads(incoming)
        if not isinstance(a,dict) or not isinstance(b,dict):raise Invalid('note object required')
        for d in (a,b):
            if 'sections' in d:
                if not isinstance(d['sections'],list) or any(not isinstance(i,dict) or 'id' not in i for i in d['sections']):raise Invalid('section shape')
                if len({i['id'] for i in d['sections']})!=len(d['sections']):raise Invalid('duplicate section')
        if existing is None:return incoming
        if incoming is None:return existing
        out=copy.deepcopy(a)
        for k,v in b.items():
            if k=='sections' and k in out:
                by={i['id']:i for i in out[k]}
                for item in v:
                    if item['id'] in by:
                        if by[item['id']]!=item:raise Invalid('section conflict')
                    else:out[k].append(item);by[item['id']]=item
            elif k in out and out[k]!=v:raise Invalid('note conflict '+k)
            else:out[k]=v
        return json.dumps(out,ensure_ascii=False)
    except (TypeError,KeyError,json.JSONDecodeError) as e:raise Invalid('invalid note') from e
