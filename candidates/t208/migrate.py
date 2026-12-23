import json, pathlib, yaml, hashlib
import argparse
parser=argparse.ArgumentParser()
parser.add_argument('--source',type=pathlib.Path,required=True,help='Pinned framework/current/modules directory')
parser.add_argument('--output',type=pathlib.Path,default=pathlib.Path(__file__).parent)
args=parser.parse_args()
src=args.source; ROOT=args.output
(ROOT/'modules').mkdir(parents=True,exist_ok=True)
docs=[json.loads(p.read_text()) for p in sorted(src.glob('*.json'))]
names={}
for d in docs:
 m=d['module']
 for t in d['definition']['elements']: names[t['id']]=m+'.'+t['name']
 for r in d['definition']['relations']:
  names[r['id']]=m+'.'+{'R001':'dependencies','R002':'checks','R003':'targets','R004':'evidence'}[r['id']]
 for f in d['function']['operations']: names[f['id']]=m+'.'+f['name']
def expr(v):
 if isinstance(v,str):
  if v.startswith('$'): return v[1:]
  return repr(v)
 if v is None: return 'null'
 if isinstance(v,bool): return 'true' if v else 'false'
 if isinstance(v,(float,int)): return repr(v)
 if isinstance(v,list): return '['+', '.join(map(expr,v))+']'
 if len(v)!=1: raise ValueError(v)
 k,a=next(iter(v.items()))
 if k in ('eq','ne','gte'):
  return '('+(' '+{'eq':'==','ne':'!=','gte':'>='}[k]+' ').join(map(expr,a))+')'
 if k in ('and','or'):return '('+(' '+k+' ').join(map(expr,a))+')'
 if k in ('nonblank',):return k+'('+expr(a)+')'
 if k in ('size','collection','acyclic'):return {'collection':'collect'}.get(k,k)+'('+repr(names[a])+')'
 if k in ('all','sum','incoming_count'):
  args=[repr(names[a['relation']])]
  if k=='incoming_count':args.append(expr(a['to']))
  else:
   args.append(expr(a['from']))
   if k=='sum':args.append(repr(a['attribute']))
   if 'where' in a:args.append(repr(expr(a['where'])))
  return k+'('+', '.join(args)+')'
 if k in ('merge','percent'):return k+'('+', '.join(expr(z) for z in a.values())+')'
 raise ValueError((k,a))
def typ(v,local,label,types):
 if isinstance(v,str):return v
 if 'ref' in v:return 'Ref<'+names[v['ref']]+'>'
 if 'optional' in v:return typ(v['optional'],local,label,types)+'?'
 if 'enum' in v:
  matches=[n for n,d in types.items() if d.get('kind')=='enum' and d['values']==v['enum']]
  if len(matches)==1:return local+'.'+matches[0]
  n=label
  if n in types:raise ValueError(n)
  types[n]={'kind':'enum','values':v['enum'],'open':False}
  return local+'.'+n
 raise ValueError(v)
def maprefs(o):
 if isinstance(o,str):return names.get(o,o)
 if isinstance(o,list):return [maprefs(z) for z in o]
 if isinstance(o,dict):return {names.get(k,k):maprefs(v) for k,v in o.items()}
 return o
def flow(f):
 out={'entry':f['entry'],'steps':{}}
 for s in f['steps']:
  a={k:maprefs(v) for k,v in s.items() if k not in ('id','kind','description','conditions')}
  kind=s['kind']
  if kind=='decision':
   instruction=s.get('description','依目前資料判定 '+s.get('name','下一步'))
   if s.get('name')=='verify_coverage':
    a['kind']='verify'
    a['verify']={'capability':'flow.verify','target':'effective_state','criteria':[instruction]}
   else:
    a['perform']={'bind':'decision','capability':'flow.decide','instruction':instruction,'result':'Text'}
    a['kind']='perform'
  else:
   a['kind']=kind
   if 'description' in s:a['description']=s['description']
  if 'conditions' in s:a['conditions']={names.get(k,k):expr(v) for k,v in s['conditions'].items()}
  out['steps'][s['id']]=a
 return out
for d in docs:
 m=d['module'];types={};relations={};functions={};invariants={}
 for t in d['definition']['elements']:
  n=t['name']; fields={}
  for k,v in t['attrs'].items():fields[k]=typ(v,m,n+'_'+k,types)
  types[n]={'kind':'record','fields':fields}
 for r in d['definition']['relations']:
  n=names[r['id']].split('.')[1]
  relations[n]={k:(names[v] if k in ('from','to') else v) for k,v in r.items() if k!='id'}
 rules=d['constraint']['rules']
 for c in rules:
  if c.get('scope')=='all':invariants[c['id']]=expr(c['require'])
 for f in d['function']['operations']:
  n=f['name']; inputs={k:typ(v,m,n+'_'+k,types) for k,v in f['inputs'].items()}
  req=[expr(c['require']) for c in rules if c.get('operation')==f['id']]
  body=[]
  for e in f.get('effects',[]):
   k,v=next(iter(e.items()))
   if k=='create':body.append({'create':{'type':names[v['type']],'attrs':{a:expr(b) for a,b in v['attrs'].items()},'bind':v['as']}})
   elif k=='set':body.append({'set':[expr(v[0]),expr(v[1])]})
   elif k in ('link','unlink'):body.append({k:[names[v[0]],expr(v[1]),expr(v[2])]})
   elif k=='delete':body.append({'delete':expr(v)})
   else:raise ValueError(k)
  if 'return' in f:body.append({'return':expr(f['return'])})
  if 'flow' in f:body.append({'flow':flow(f['flow'])})
  result='FlowResult' if 'flow' in f else 'Number?' if f['id']=='F031' else 'List<Ref<Feedback.Issue>>' if f['id']=='F009' else 'Null'
  fn={'inputs':inputs,'result':result,'description':f.get('description',''),'body':body}
  if req:fn['requires']=req
  if f.get('flow_only'):fn['visibility']='flow'
  functions[n]=fn
 comp={}
 if types:comp['types']=types
 if relations:comp['relations']=relations
 if functions:comp['functions']=functions
 if invariants:comp['invariants']=invariants
 if 'task_types' in d:comp['guidance']=d['task_types']
 doc={'components':{m:comp}}
 if d['parents']:doc={'extends':d['parents'],**doc}
 (ROOT/'modules'/f'{m}.yaml').write_text(yaml.safe_dump(doc,allow_unicode=True,sort_keys=False,width=120))
manifest={'source_commit':'03a9f1d627dc3a5bdd38c64e93f9cae08e1141f2','identities':names,'source_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in src.glob('*.json')}}
(ROOT/'identity-map.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
