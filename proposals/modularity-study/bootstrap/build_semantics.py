"""Authoring helpers for the executable semantics model."""
import json
from pathlib import Path

def lit(x): return {'kind':'lit','value':x}
def var(x): return {'kind':'var','name':x}
def cond(t,a,b): return {'kind':'if','test':t,'then':a,'else':b}
def prim_node(name,args): return {'kind':'prim','name':name,'args':args}
def call_node(name,args): return {'kind':'call','name':name,'args':args}
def raw(name,*args):
    # Primitive argument lists are the one literal construction needed by the kernel.
    # A list expression is encoded by cons; cons itself takes an argument list.
    return prim_node(lit(name),{'kind':'arguments','items':list(args)})
def p(name,*args): return raw(name,*args)
def call(name,*args): return call_node(lit(name),{'kind':'arguments','items':list(args)})
def get(x,k): return p('get',x,lit(k))
def eq(a,b): return p('eq',a,b)
def fn(params,body): return {'params':params,'body':body}
n,e,d=var('node'),var('env'),var('defs')
kind=get(n,'kind')
ev=lambda node,env=e:call('eval',node,env,d)
unknown=p('fail',lit('unknown node'))
cases=[
 ('lit',get(n,'value')),
 ('var',p('get',e,get(n,'name'))),
 ('if',cond(ev(get(n,'test')),ev(get(n,'then')),ev(get(n,'else')))),
 ('call',call('dispatch',ev(get(n,'name')),ev(get(n,'args')),d)),
 ('prim',prim_node(ev(get(n,'name')),ev(get(n,'args')))),
 ('let',call('eval',get(n,'body'),p('put',e,get(n,'name'),ev(get(n,'value'))),d)),
 ('arguments',call('eval_list',get(n,'items'),e,d))
]
body=unknown
for k,v in reversed(cases): body=cond(eq(kind,lit(k)),v,body)
params,values=var('params'),var('values')
bind=cond(p('empty',params),
          cond(p('empty',values),lit({}),p('fail',lit('arity'))),
          cond(p('empty',values),p('fail',lit('arity')),
               p('put',call('bind',p('tail',params),p('tail',values)),
                 p('head',params),p('head',values))))
# Duplicate parameter names are invalid in the object language as well.
bind=cond(p('empty',params),bind,
          cond(call('contains',p('tail',params),p('head',params)),
               p('fail',lit('duplicate parameter')),bind))
f=call('lookup',d,var('name'))
# dispatch uses a helper to avoid mutable local bindings.
defs={
 'eval':fn(['node','env','defs'],body),
 'eval_list':fn(['items','env','defs'],cond(p('empty',var('items')),lit([]),
     p('cons',ev(p('head',var('items'))),call('eval_list',p('tail',var('items')),e,d)))),
 'bind':fn(['params','values'],bind),
 'lookup':fn(['defs','name'],p('get',d,var('name'))),
 'dispatch':fn(['name','values','defs'],call('apply_function',f,values,d)),
 'apply_function':fn(['function','values','defs'],
     call('eval',get(var('function'),'body'),
          call('bind',get(var('function'),'params'),values),d))
}
# Additional semantic functions use the same expression language.
# A finite contract maps a case key to allowed observable outcomes.
# Map keys are text, so this model uses explicit case identifiers.
cases_var=var('cases'); need=var('need'); offer=var('offer')
case=var('case')
defs.update({
 'subset':fn(['a','b'],cond(p('empty',var('a')),lit(True),
     cond(call('contains',var('b'),p('head',var('a'))),
          call('subset',p('tail',var('a')),var('b')),lit(False)))),
 'contains':fn(['items','item'],cond(p('empty',var('items')),lit(False),
     cond(eq(p('head',var('items')),var('item')),lit(True),
          call('contains',p('tail',var('items')),var('item'))))),
 'refines_cases':fn(['cases','need','offer'],cond(p('empty',cases_var),lit(True),
     cond(eq(p('get',offer,p('head',cases_var)),lit([])),lit(False),
       cond(call('subset',p('get',offer,p('head',cases_var)),p('get',need,p('head',cases_var))),
            call('refines_cases',p('tail',cases_var),need,offer),lit(False))))),
 'advance':fn(['transitions','state','operation'],
     p('get',p('get',var('transitions'),var('state')),var('operation')))
})
# The kernel evaluates argument-list syntax left to right.
Path(__file__).with_name('semantics.json').write_text(json.dumps(defs,ensure_ascii=False,indent=2)+'\n')

# Module execution semantics. State is passed explicitly and never mutated.
def let(name,value,body): return {'kind':'let','name':name,'value':value,'body':body}
def lets(items,body):
    for name,value in reversed(items): body=let(name,value,body)
    return body
def g(x,*keys):
    for k in keys: x=p('get',x,lit(k))
    return x
def put(x,k,v): return p('put',x,k,v)
def dynamic(name,*args): return call_node(name,{'kind':'arguments','items':list(args)})
def fail(message): return p('fail',lit(message))
def guard(test,body,message): return cond(test,body,fail(message))
def V(*names): return [var(n) for n in names]
model,st,mod,port,op,args,dvar=V('model','state','module','port','operation','args','defs')
local=call('local',st,mod)
def local_at(s,m): return p('get',g(s,'data'),m)
def with_local(s,m,v): return put(s,lit('data'),put(g(s,'data'),m,v))
def session_at(s,m,port): return p('get',p('get',g(s,'sessions'),m),port)
def with_session(s,m,port,v):
    return put(s,lit('sessions'),put(g(s,'sessions'),m,
               put(p('get',g(s,'sessions'),m),port,v)))
def env_for(a,l,v):
    return put(put(put(lit({}),lit('args'),a),lit('local'),l),lit('vars'),v)

keys,view,localv=V('keys','view','local')
project_keys=cond(p('empty',keys),lit({}),
    let('key',p('head',keys),
        put(call('project_keys',p('tail',keys),view,localv),var('key'),
            p('get',localv,p('get',view,var('key'))))))
defs.update({
 'local':fn(['state','module'],local_at(st,mod)),
 'project':fn(['view','local'],call('project_keys',p('keys',view),view,localv)),
 'project_keys':fn(['keys','view','local'],project_keys),
})
endpoint=call('endpoint',model,mod,port)
contract=call('contract',model,mod,port)
spec=p('get',g(var('contract'),'operations'),op)
before=call('project',g(var('endpoint'),'view'),local)
next_session=call('advance',g(var('contract'),'transitions'),
                  call('session',st,mod,port),op)
invoked=lets([
 ('endpoint',endpoint),('contract',contract),('spec',spec),('before',before),
 ('allowed',dynamic(g(var('spec'),'pre'),var('before'),args)),
 ],guard(var('allowed'),lets([
 ('next',next_session),
 ('staged',call('with_session',st,mod,port,var('next'))),
 ('steps',p('get',p('get',g(p('get',g(model,'modules'),mod),'bodies'),port),op)),
 ('out',call('steps',var('steps'),model,var('staged'),mod,args,lit({}),dvar)),
 ('after',call('project',g(var('endpoint'),'view'),call('local',g(var('out'),'state'),mod))),
 ],guard(dynamic(g(var('spec'),'post'),var('before'),args,var('after'),g(var('out'),'value')),
         var('out'),'postcondition')), 'precondition'))
steps,variables,step=V('steps','variables','step')
tail=p('tail',steps)
env_now=call('env',args,local,variables)
evaluate_step=lambda x:call('eval',x,env_now,dvar)
rest=lambda s,v:call('steps',tail,model,s,mod,args,v,dvar)
kind=g(step,'kind')
step_set=lets([
 ('key',g(step,'target')),
 ('existing',p('get',local,var('key'))),
 ('updated',put(local,var('key'),evaluate_step(g(step,'value')))),
 ],rest(call('with_local',st,mod,var('updated')),variables))
step_call=lets([
 ('out',call('required',model,st,mod,g(step,'port'),g(step,'operation'),
             evaluate_step(g(step,'args')),dvar)),
 ],rest(g(var('out'),'state'),put(variables,g(step,'bind'),g(var('out'),'value'))))
step_return=guard(p('empty',tail),
    put(put(lit({}),lit('state'),st),lit('value'),evaluate_step(g(step,'value'))),'early return')
step_logic=let('step',p('head',steps),
    cond(eq(kind,lit('set')),step_set,
    cond(eq(kind,lit('call')),step_call,
    cond(eq(kind,lit('return')),step_return,fail('unknown step')))))
binding=p('get',p('get',g(model,'bindings'),mod),port)
required_contract=p('get',g(p('get',g(model,'modules'),mod),'requires'),port)
offered_contract=g(p('get',g(p('get',g(model,'modules'),var('provider')),'provides'),
                           var('offered')),'contract')
required=lets([
 ('binding',binding),('provider',g(var('binding'),'module')),('offered',g(var('binding'),'port')),
 ('need',required_contract),('offer',offered_contract)
 ],guard(eq(var('need'),var('offer')),
         call('invoke',model,st,var('provider'),var('offered'),op,args,dvar),'contract mismatch'))
defs.update({
 'endpoint':fn(['model','module','port'],p('get',g(p('get',g(model,'modules'),mod),'provides'),port)),
 'contract':fn(['model','module','port'],p('get',g(model,'contracts'),g(call('endpoint',model,mod,port),'contract'))),
 'session':fn(['state','module','port'],session_at(st,mod,port)),
 'with_local':fn(['state','module','value'],with_local(st,mod,var('value'))),
 'with_session':fn(['state','module','port','value'],with_session(st,mod,port,var('value'))),
 'env':fn(['args','local','vars'],env_for(args,localv,var('vars'))),
 'invoke':fn(['model','state','module','port','operation','args','defs'],invoked),
 'steps':fn(['steps','model','state','module','args','variables','defs'],
            cond(p('empty',steps),fail('missing return'),step_logic)),
 'required':fn(['model','state','module','port','operation','args','defs'],required)
})
# Regenerate after the additional semantic definitions.
Path(__file__).with_name('semantics.json').write_text(json.dumps(defs,ensure_ascii=False,separators=(',',':'))+'\n')

# Structural admission for the synchronous subset.
key,ctx=V('key','context')
def all_keys(ks,predicate,context,defs):
    return call('all_keys',ks,lit(predicate),context,defs)
def same_keys(a,b):
    return bothkeys(call('subset',p('keys',a),p('keys',b)),
                    call('subset',p('keys',b),p('keys',a)))
def bothkeys(a,b): return cond(a,b,lit(False))
def context(**kw):
    v=lit({})
    for k,x in kw.items(): v=put(v,lit(k),x)
    return v
def all_map(m,predicate,c): return all_keys(p('keys',m),predicate,c,dvar)
cmod=g(ctx,'module')
cmodel=g(ctx,'model')
cp= g(ctx,'port')
endpoint_v=p('get',g(cmod,'provides'),key)
contract_v=p('get',g(cmodel,'contracts'),g(endpoint_v,'contract'))
body_v=p('get',g(cmod,'bodies'),key)
req_id=p('get',g(cmod,'requires'),key)
binding_v=p('get',p('get',g(cmodel,'bindings'),g(ctx,'name')),key)
provider_v=p('get',g(cmodel,'modules'),g(binding_v,'module'))
offered_v=p('get',g(provider_v,'provides'),g(binding_v,'port'))
defs.update({
 'all_keys':fn(['keys','predicate','context','defs'],
     cond(p('empty',keys),lit(True),
          cond(dynamic(var('predicate'),p('head',keys),ctx,dvar),
               call('all_keys',p('tail',keys),var('predicate'),ctx,dvar),lit(False)))),
 'valid_operation':fn(['key','context','defs'],
     let('operation_spec',p('get',g(ctx,'operations'),key),
         bothkeys(eq(p('kind',p('get',dvar,g(var('operation_spec'),'pre'))),lit('map')),
                  eq(p('kind',p('get',dvar,g(var('operation_spec'),'post'))),lit('map'))))),
 'valid_transition':fn(['key','context','defs'],
     call('subset',p('keys',p('get',g(ctx,'transitions'),key)),p('keys',g(ctx,'operations')))),
 'valid_contract':fn(['key','context','defs'],
     lets([('contract_spec',p('get',g(g(ctx,'model'),'contracts'),key)),
           ('contract_ctx',context(operations=g(var('contract_spec'),'operations'),
                                   transitions=g(var('contract_spec'),'transitions')))],
          bothkeys(all_map(g(var('contract_spec'),'operations'),'valid_operation',var('contract_ctx')),
                   all_map(g(var('contract_spec'),'transitions'),'valid_transition',var('contract_ctx'))))),
 'valid_port':fn(['key','context','defs'],
     lets([('endpoint_spec',endpoint_v),('contract_spec',contract_v),('body_spec',body_v)],
          same_keys(g(var('contract_spec'),'operations'),var('body_spec')))),
 'valid_requirement':fn(['key','context','defs'],
     lets([('binding_spec',binding_v),('provider_spec',provider_v),
           ('offered_spec',offered_v)],
          eq(req_id,g(var('offered_spec'),'contract')))),
 'valid_module':fn(['key','context','defs'],
     lets([('module_spec',p('get',g(cmodel,'modules'),key)),
           ('module_ctx',context(module=var('module_spec'),model=cmodel,name=key))],
          bothkeys(same_keys(g(var('module_spec'),'provides'),g(var('module_spec'),'bodies')),
           bothkeys(same_keys(g(var('module_spec'),'requires'),
                              p('get',g(cmodel,'bindings'),key)),
            bothkeys(all_map(g(var('module_spec'),'provides'),'valid_port',var('module_ctx')),
                     all_map(g(var('module_spec'),'requires'),'valid_requirement',var('module_ctx'))))))),
 'valid_model':fn(['model','defs'],
     bothkeys(same_keys(g(model,'modules'),g(model,'bindings')),
      bothkeys(all_map(g(model,'contracts'),'valid_contract',context(model=model)),
               all_map(g(model,'modules'),'valid_module',context(model=model)))))
})
Path(__file__).with_name('semantics.json').write_text(json.dumps(defs,ensure_ascii=False,separators=(',',':'))+'\n')

defs['execute']=fn(['model','state','module','port','operation','args','defs'],
    guard(call('valid_model',model,dvar),
          call('invoke',model,st,mod,port,op,args,dvar),'invalid model'))
Path(__file__).with_name('semantics.json').write_text(json.dumps(defs,ensure_ascii=False,separators=(',',':'))+'\n')

# Structural validation of records, collections and primitive values.
v,typ,types,fields=V('value','type','types','fields')
tk=g(typ,'kind')
value_kind=p('kind',v)
valid_value=cond(eq(tk,lit('primitive')),eq(value_kind,g(typ,'name')),
    cond(eq(tk,lit('ref')),call('valid_record',p('get',types,g(typ,'name')),v,types,dvar),
    cond(eq(tk,lit('map')),cond(eq(value_kind,lit('map')),
        call('valid_map',p('keys',v),v,g(typ,'item'),types,dvar),lit(False)),
    cond(eq(tk,lit('list')),cond(eq(value_kind,lit('list')),
        call('valid_list',v,g(typ,'item'),types,dvar),lit(False)),fail('unknown type descriptor')))))
field_spec=p('get',g(ctx,'fields'),key)
field_present=call('contains',p('keys',g(ctx,'value')),key)
field_valid=cond(field_present,
    call('valid_value',g(field_spec,'type'),p('get',g(ctx,'value'),key),g(ctx,'types'),dvar),
    g(field_spec,'optional'))
record_context=context(fields=fields,value=v,types=types)
defs.update({
 'valid_value':fn(['type','value','types','defs'],valid_value),
 'valid_record':fn(['fields','value','types','defs'],
     cond(eq(value_kind,lit('map')),
       bothkeys(call('subset',p('keys',v),p('keys',fields)),
                all_map(fields,'valid_field',record_context)),lit(False))),
 'valid_field':fn(['key','context','defs'],field_valid),
 'valid_map':fn(['keys','value','type','types','defs'],
     cond(p('empty',keys),lit(True),
       bothkeys(call('valid_value',typ,p('get',v,p('head',keys)),types,dvar),
                call('valid_map',p('tail',keys),v,typ,types,dvar)))),
 'valid_list':fn(['value','type','types','defs'],
     cond(p('empty',v),lit(True),
       bothkeys(call('valid_value',typ,p('head',v),types,dvar),
                call('valid_list',p('tail',v),typ,types,dvar))))
})
Path(__file__).with_name('semantics.json').write_text(json.dumps(defs,ensure_ascii=False,separators=(',',':'))+'\n')
