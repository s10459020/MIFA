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
 ('allowed',call('operation_pre',var('spec'),var('before'),args,dvar)),
 ],guard(var('allowed'),lets([
 ('next',next_session),
 ('staged',call('with_session',st,mod,port,var('next'))),
 ('steps',p('get',p('get',g(p('get',g(model,'modules'),mod),'bodies'),port),op)),
 ('out',call('steps',var('steps'),model,var('staged'),mod,args,lit({}),dvar)),
 ('after',call('project',g(var('endpoint'),'view'),call('local',g(var('out'),'state'),mod))),
 ],guard(call('operation_post',var('spec'),var('before'),args,var('after'),g(var('out'),'value'),dvar),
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
 ],guard(call('compatible_contracts',model,var('need'),var('offer'),dvar),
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
         cond(call('contains',p('keys',var('operation_spec')),lit('cases')),
              call('valid_table',var('operation_spec'),dvar),
              bothkeys(eq(p('kind',p('get',dvar,g(var('operation_spec'),'pre'))),lit('map')),
                       eq(p('kind',p('get',dvar,g(var('operation_spec'),'post'))),lit('map')))))),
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
          call('compatible_contracts',cmodel,req_id,g(var('offered_spec'),'contract'),dvar))),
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

# Parse type names inside the model. Generic syntax is Map<T> or List<T>.
chars,rest,name=V('chars','rest','name')
is_char=lambda xs,c:cond(p('empty',xs),lit(False),eq(p('head',xs),lit(c)))
# take_name stops at angle brackets. Unknown names are rejected during resolution.
take_name=cond(p('empty',chars),context(name=lit([]),rest=chars),
    cond(cond(is_char(chars,'<'),lit(True),is_char(chars,'>')),context(name=lit([]),rest=chars),
         let('tail_result',call('take_name',p('tail',chars)),
             context(name=p('cons',p('head',chars),g(var('tail_result'),'name')),
                     rest=g(var('tail_result'),'rest')))))
parsed_name=p('join',g(var('token'),'name'))
tail_chars=g(var('token'),'rest')
nested=call('parse_type',p('tail',tail_chars))
generic=lets([('nested',nested),('remaining',g(var('nested'),'rest'))],
    guard(is_char(var('remaining'),'>'),
      context(type=context(kind=cond(eq(var('name'),lit('Map')),lit('map'),lit('list')),
                           item=g(var('nested'),'type')),
              rest=p('tail',var('remaining'))),'missing >'))
simple=cond(eq(var('name'),lit('Int')),context(kind=lit('primitive'),name=lit('int')),
       cond(eq(var('name'),lit('Bool')),context(kind=lit('primitive'),name=lit('bool')),
       cond(eq(var('name'),lit('Text')),context(kind=lit('primitive'),name=lit('text')),
            context(kind=lit('ref'),name=var('name')))))
parsed=cond(cond(eq(var('name'),lit('Map')),lit(True),eq(var('name'),lit('List'))),
    guard(is_char(tail_chars,'<'),generic,'missing <'),
    context(type=simple,rest=tail_chars))
defs.update({
 'take_name':fn(['chars'],take_name),
 'parse_type':fn(['chars'],lets([('token',call('take_name',chars)),('name',parsed_name)],
                         guard(cond(p('empty',g(var('token'),'name')),lit(False),lit(True)),parsed,'empty type'))),
 'parse_complete':fn(['name'],let('parsed',call('parse_type',p('chars',name)),
                         guard(p('empty',g(var('parsed'),'rest')),g(var('parsed'),'type'),'trailing type input')))
})

# Convert a structural model's type declarations to descriptors in the model.
items,source,acc=V('items','source','acc')
field=var('field')
optional=cond(call('contains',p('keys',field),lit('optional')),g(field,'optional'),lit(False))
field_result=context(type=call('parse_complete',g(field,'type')),optional=optional)
field_at=p('get',source,p('head',items))
field_loop=cond(p('empty',items),acc,
    let('field',field_at,call('schema_fields',p('tail',items),source,
                              put(acc,p('head',items),field_result))))
qualified=p('join',p('cons',var('module_name'),p('cons',lit('::'),p('cons',p('head',items),lit([])))))
type_at=p('get',g(var('module_spec'),'types'),p('head',items))
type_loop=cond(p('empty',items),acc,
    call('schema_types',p('tail',items),var('module_spec'),var('module_name'),
         put(acc,qualified,call('schema_fields',p('keys',g(type_at,'fields')),
                                g(type_at,'fields'),lit({})))))
mod_at=p('get',g(source,'modules'),p('head',items))
module_loop=cond(p('empty',items),acc,
    let('module_spec',mod_at,
        call('schema_modules',p('tail',items),source,
             call('schema_types',p('keys',cond(call('contains',p('keys',var('module_spec')),lit('types')),g(var('module_spec'),'types'),lit({}))),var('module_spec'),
                  p('head',items),acc))))
defs.update({
 'schema_fields':fn(['items','source','acc'],field_loop),
 'schema_types':fn(['items','module_spec','module_name','acc'],type_loop),
 'schema_modules':fn(['items','source','acc'],module_loop),
 'schema':fn(['source'],call('schema_modules',p('keys',g(source,'modules')),source,lit({})))
})
Path(__file__).with_name('semantics.json').write_text(json.dumps(defs,ensure_ascii=False,separators=(',',':'))+'\n')

# Finite contracts. Each row specifies one accepted input and its allowed outcomes.
rows,row,before,arguments=V('rows','row','before','arguments')
specv,after,result=V('spec','after','result')
has=lambda m,k:call('contains',p('keys',m),lit(k))
outcome=context(value=result,state=after)
matching=bothkeys(eq(g(row,'before'),before),eq(g(row,'args'),arguments))
find_outcomes=cond(p('empty',rows),lit([]),
    let('row',p('head',rows),cond(matching,g(row,'outcomes'),
          call('find_outcomes',p('tail',rows),before,arguments))))
accepted=call('find_outcomes',g(specv,'cases'),before,arguments)
defs.update({
 'find_outcomes':fn(['rows','before','arguments'],find_outcomes),
 'operation_pre':fn(['spec','before','arguments','defs'],
     cond(has(specv,'cases'),cond(p('empty',accepted),lit(False),lit(True)),
          dynamic(g(specv,'pre'),before,arguments))),
 'operation_post':fn(['spec','before','arguments','after','result','defs'],
     cond(has(specv,'cases'),call('contains',accepted,outcome),
          dynamic(g(specv,'post'),before,arguments,after,result))),
 'valid_rows':fn(['rows','seen'],cond(p('empty',rows),lit(True),
     let('row',p('head',rows),
       bothkeys(cond(p('empty',g(row,'outcomes')),lit(False),lit(True)),
       bothkeys(cond(call('contains',var('seen'),context(before=g(row,'before'),args=g(row,'args'))),
                     lit(False),lit(True)),
         call('valid_rows',p('tail',rows),
              p('cons',context(before=g(row,'before'),args=g(row,'args')),var('seen')))))))),
 'valid_table':fn(['spec','defs'],
     bothkeys(has(specv,'signature'),call('valid_rows',g(specv,'cases'),lit([])))),
})
# Row comparison is directional. Empty offered outcomes reject the required input.
needrow,offerrows=V('needrow','offerrows')
row_offer=call('find_outcomes',offerrows,g(needrow,'before'),g(needrow,'args'))
row_checks=cond(p('empty',rows),lit(True),
    let('needrow',p('head',rows),
      bothkeys(cond(p('empty',row_offer),lit(False),lit(True)),
        bothkeys(call('subset',row_offer,g(needrow,'outcomes')),
                 call('refines_rows',p('tail',rows),offerrows)))))
defs['refines_rows']=fn(['rows','offerrows'],row_checks)

# Protocol inclusion over deterministic finite transition maps.
nt,ot,ns,os,seen=V('need_trans','offer_trans','need_state','offer_state','seen')
pair={'kind':'arguments','items':[ns,os]}
nmap=p('get',nt,ns)
omap=cond(call('contains',p('keys',ot),os),p('get',ot,os),lit({}))
edge_ctx=context(need_trans=nt,offer_trans=ot,need_state=ns,offer_state=os,seen=seen)
edge=bothkeys(call('contains',p('keys',omap),key),
    call('protocol_refines',nt,ot,p('get',nmap,key),p('get',omap,key),
         p('cons',pair,seen),dvar))
defs.update({
 'protocol_edge':fn(['key','context','defs'],
     lets([('need_trans',g(ctx,'need_trans')),('offer_trans',g(ctx,'offer_trans')),
           ('need_state',g(ctx,'need_state')),('offer_state',g(ctx,'offer_state')),('seen',g(ctx,'seen'))],edge)),
 'protocol_refines':fn(['need_trans','offer_trans','need_state','offer_state','seen','defs'],
     cond(call('contains',seen,pair),lit(True),
       cond(call('contains',p('keys',nt),ns),
            all_keys(p('keys',nmap),'protocol_edge',edge_ctx,dvar),lit(True)))),
})
nc,oc=V('need','offer')
nops=g(nc,'operations'); oops=g(oc,'operations')
nop=p('get',nops,key); oop=p('get',oops,key)
table_ctx=context(need=nc,offer=oc)
table_op=bothkeys(call('contains',p('keys',oops),key),
    bothkeys(eq(g(nop,'signature'),g(oop,'signature')),
             call('refines_rows',g(nop,'cases'),g(oop,'cases'))))
defs.update({
 'table_operation':fn(['key','context','defs'],
     let('need',g(ctx,'need'),let('offer',g(ctx,'offer'),table_op))),
 'table_refines':fn(['need','offer','defs'],
     bothkeys(all_keys(p('keys',nops),'table_operation',table_ctx,dvar),
       call('protocol_refines',g(nc,'transitions'),g(oc,'transitions'),
            g(nc,'initial'),g(oc,'initial'),lit([]),dvar))),
 'compatible_contracts':fn(['model','need_id','offer_id','defs'],
     cond(eq(var('need_id'),var('offer_id')),lit(True),
       lets([('need',p('get',g(model,'contracts'),var('need_id'))),
             ('offer',p('get',g(model,'contracts'),var('offer_id')))],
         cond(bothkeys(has(nc,'table'),has(oc,'table')),
              call('table_refines',nc,oc,dvar),lit(False)))))
})
Path(__file__).with_name('semantics.json').write_text(json.dumps(defs,ensure_ascii=False,separators=(',',':'))+'\n')

# Resolve parsed references against the schema and validate source values.
desc,schemas=V('descriptor','types')
dk=g(desc,'kind')
valid_desc=cond(eq(dk,lit('primitive')),
    call('contains',lit(['int','bool','text']),g(desc,'name')),
    cond(eq(dk,lit('ref')),call('contains',p('keys',schemas),g(desc,'name')),
    cond(cond(eq(dk,lit('map')),lit(True),eq(dk,lit('list'))),
         call('valid_descriptor',g(desc,'item'),schemas),lit(False))))
field_ctx=context(fields=g(ctx,'fields'),types=g(ctx,'types'))
defs.update({
 'valid_descriptor':fn(['descriptor','types'],valid_desc),
 'valid_schema_field':fn(['key','context','defs'],
    call('valid_descriptor',g(p('get',g(ctx,'fields'),key),'type'),g(ctx,'types'))),
 'valid_schema_type':fn(['key','context','defs'],
    all_map(p('get',g(ctx,'types'),key),'valid_schema_field',
            context(fields=p('get',g(ctx,'types'),key),types=g(ctx,'types')))),
 'valid_schema':fn(['types','defs'],all_map(schemas,'valid_schema_type',context(types=schemas))),
 'validate_source':fn(['value','source','defs'],
    let('types',call('schema',source),
        bothkeys(call('valid_schema',var('types'),dvar),
                 call('valid_value',context(kind=lit('ref'),name=lit('Core::Model')),v,var('types'),dvar))))
})
Path(__file__).with_name('semantics.json').write_text(json.dumps(defs,ensure_ascii=False,separators=(',',':'))+'\n')

# Check finite table rows against the declared signature.
typed_values=V('values','signature')
matches=call('valid_value',call('parse_complete',p('get',g(ctx,'types'),key)),
             p('get',g(ctx,'values'),key),lit({}),dvar)
matches_fields=bothkeys(same_keys(var('values'),var('signature')),
    all_map(var('signature'),'matches_field',context(values=var('values'),types=var('signature'))))
outcome_valid=bothkeys(same_keys(var('outcome'),lit({'value':0,'state':0})),
    bothkeys(call('valid_value',call('parse_complete',g(var('signature'),'result')),
                  g(var('outcome'),'value'),lit({}),dvar),
             call('matches_fields',g(var('outcome'),'state'),g(var('signature'),'state'),dvar)))
defs.update({
 'matches_field':fn(['key','context','defs'],matches),
 'matches_fields':fn(['values','signature','defs'],matches_fields),
 'valid_outcomes':fn(['outcomes','signature','defs'],
     cond(p('empty',var('outcomes')),lit(True),
       let('outcome',p('head',var('outcomes')),
           bothkeys(outcome_valid,call('valid_outcomes',p('tail',var('outcomes')),var('signature'),dvar))))),
 'valid_rows_typed':fn(['rows','seen','signature','defs'],
     cond(p('empty',rows),lit(True),
       let('row',p('head',rows),
        bothkeys(call('matches_fields',g(row,'before'),g(var('signature'),'state'),dvar),
         bothkeys(call('matches_fields',g(row,'args'),g(var('signature'),'inputs'),dvar),
          bothkeys(cond(p('empty',g(row,'outcomes')),lit(False),lit(True)),
           bothkeys(call('valid_outcomes',g(row,'outcomes'),var('signature'),dvar),
            bothkeys(cond(call('contains',var('seen'),context(before=g(row,'before'),args=g(row,'args'))),
                          lit(False),lit(True)),
             call('valid_rows_typed',p('tail',rows),
                  p('cons',context(before=g(row,'before'),args=g(row,'args')),var('seen')),var('signature'),dvar))))))))),
 'valid_table':fn(['spec','defs'],
     bothkeys(has(specv,'signature'),call('valid_rows_typed',g(specv,'cases'),lit([]),g(specv,'signature'),dvar)))
})
Path(__file__).with_name('semantics.json').write_text(json.dumps(defs,ensure_ascii=False,separators=(',',':'))+'\n')

# Identifier grammar is checked before reference resolution.
import string
letters=list(string.ascii_letters+'_')
digits=list(string.digits)
cs=var('chars')
take_segment=cond(p('empty',cs),context(name=lit([]),rest=cs),
    cond(is_char(cs,':'),context(name=lit([]),rest=cs),
      let('part',call('take_segment',p('tail',cs)),
          context(name=p('cons',p('head',cs),g(var('part'),'name')),rest=g(var('part'),'rest')))))
ident_tail=cond(p('empty',cs),lit(True),
    bothkeys(call('contains',lit(letters+digits),p('head',cs)),
             call('identifier_tail',p('tail',cs))))
identifier=cond(p('empty',cs),lit(False),
    bothkeys(call('contains',lit(letters),p('head',cs)),call('identifier_tail',p('tail',cs))))
segment_rest=g(var('part'),'rest')
qualified_name=cond(p('empty',segment_rest),lit(True),
    bothkeys(is_char(segment_rest,':'),
      let('remaining',p('tail',segment_rest),
        bothkeys(is_char(var('remaining'),':'),
                 call('identifier',p('tail',var('remaining')))))))
defs.update({
 'identifier_tail':fn(['chars'],ident_tail),
 'identifier':fn(['chars'],identifier),
 'take_segment':fn(['chars'],take_segment),
 'reference_name':fn(['chars'],let('part',call('take_segment',cs),
     bothkeys(call('identifier',g(var('part'),'name')),qualified_name))),
})
# parse_type's original body is built here with an identifier guard.
old=defs['parse_type']['body']
defs['parse_type']['body']=lets([('token',call('take_name',chars)),('name',parsed_name)],
    guard(call('reference_name',g(var('token'),'name')),
          cond(cond(eq(var('name'),lit('Map')),lit(True),eq(var('name'),lit('List'))),
            guard(is_char(tail_chars,'<'),generic,'missing <'),
            context(type=simple,rest=tail_chars)),'invalid type name'))
# Check declared type and field names as well as their references.
field_name_valid=bothkeys(call('identifier',p('chars',key)),
    call('valid_descriptor',g(p('get',g(ctx,'fields'),key),'type'),g(ctx,'types')))
defs['valid_schema_field']['body']=field_name_valid
old_type=defs['valid_schema_type']['body']
defs['valid_schema_type']['body']=bothkeys(call('reference_name',p('chars',key)),old_type)
Path(__file__).with_name('semantics.json').write_text(json.dumps(defs,ensure_ascii=False,separators=(',',':'))+'\n')

# A caller must respect its required contract even when the provider is broader.
required_checked=lets([
 ('binding',binding),('provider',g(var('binding'),'module')),('offered',g(var('binding'),'port')),
 ('need',required_contract),('offer',offered_contract)
 ],guard(call('compatible_contracts',model,var('need'),var('offer'),dvar),
    lets([('required_spec',p('get',g(p('get',g(model,'contracts'),var('need')),'operations'),op)),
          ('endpoint_spec',p('get',g(p('get',g(model,'modules'),var('provider')),'provides'),var('offered'))),
          ('before',call('project',g(var('endpoint_spec'),'view'),call('local',st,var('provider'))))],
      guard(call('operation_pre',var('required_spec'),var('before'),args,dvar),
        lets([('out',call('invoke',model,st,var('provider'),var('offered'),op,args,dvar)),
              ('after',call('project',g(var('endpoint_spec'),'view'),
                            call('local',g(var('out'),'state'),var('provider'))))],
          guard(call('operation_post',var('required_spec'),var('before'),args,var('after'),g(var('out'),'value'),dvar),
                var('out'),'required postcondition')),
        'required precondition')),
    'contract mismatch'))
defs['required']['body']=required_checked
Path(__file__).with_name('semantics.json').write_text(json.dumps(defs,ensure_ascii=False,separators=(',',':'))+'\n')

# Table signatures and row shapes are checked before compatibility is used.
defs['valid_table']['body']=bothkeys(has(specv,'signature'),
    bothkeys(eq(p('kind',g(specv,'cases')),lit('list')),
      bothkeys(call('valid_signature',g(specv,'signature'),dvar),
               call('valid_rows_typed',g(specv,'cases'),lit([]),g(specv,'signature'),dvar))))
defs.update({
 'valid_type_text':fn(['name'],
     call('valid_descriptor',call('parse_complete',var('name')),lit({}))),
 'valid_type_map':fn(['types','defs'],
     all_map(var('types'),'valid_type_entry',context(types=var('types')))),
 'valid_type_entry':fn(['key','context','defs'],
     bothkeys(call('identifier',p('chars',key)),
              call('valid_type_text',p('get',g(ctx,'types'),key)))),
 'valid_signature':fn(['signature','defs'],
     bothkeys(same_keys(var('signature'),lit({'inputs':0,'result':0,'state':0})),
      bothkeys(call('valid_type_map',g(var('signature'),'inputs'),dvar),
       bothkeys(call('valid_type_map',g(var('signature'),'state'),dvar),
                call('valid_type_text',g(var('signature'),'result'))))))
})
defs['valid_rows_typed']['body']=cond(p('empty',rows),lit(True),
    let('row',p('head',rows),bothkeys(
      same_keys(row,lit({'before':0,'args':0,'outcomes':0})),
      bothkeys(eq(p('kind',g(row,'outcomes')),lit('list')),
       # The previous body performs field, outcome and uniqueness checks.
       defs['valid_rows_typed']['body']))))
Path(__file__).with_name('semantics.json').write_text(json.dumps(defs,ensure_ascii=False,separators=(',',':'))+'\n')

contract_at=p('get',g(cmodel,'contracts'),key)
mode_operation=p('get',g(ctx,'operations'),key)
defs['mode_operation']=fn(['key','context','defs'],
    eq(has(mode_operation,'cases'),g(ctx,'table')))
old_contract=defs['valid_contract']['body']
mode=has(contract_at,'table')
mode_ok=cond(mode,eq(g(contract_at,'table'),lit(True)),lit(True))
defs['valid_contract']['body']=bothkeys(mode_ok,
    bothkeys(all_map(g(contract_at,'operations'),'mode_operation',
                     context(operations=g(contract_at,'operations'),table=mode)),old_contract))
Path(__file__).with_name('semantics.json').write_text(json.dumps(defs,ensure_ascii=False,separators=(',',':'))+'\n')

# Structured control flow is expanded into the remaining instruction sequence.
xs,ys=V('xs','ys')
defs['append']=fn(['xs','ys'],cond(p('empty',xs),ys,
    p('cons',p('head',xs),call('append',p('tail',xs),ys))))
branch=cond(evaluate_step(g(step,'test')),g(step,'then'),g(step,'else'))
continue_with=lambda seq:call('steps',call('append',seq,tail),model,st,mod,args,variables,dvar)
loop=cond(evaluate_step(g(step,'test')),
    continue_with(call('append',g(step,'body'),p('cons',step,lit([])))),
    call('steps',tail,model,st,mod,args,variables,dvar))
extended=cond(eq(kind,lit('if')),continue_with(branch),
         cond(eq(kind,lit('while')),loop,step_logic))
defs['steps']['body']=cond(p('empty',steps),fail('missing return'),
    let('step',p('head',steps),extended))
defs['steps']['body']=defs['steps']['body']
# A return exits the current operation, including nested branches and loops.
# Replace the return branch in the original step logic.
import copy
def replace_return(node):
    if isinstance(node,dict):
        if node==step_return:
            return put(put(lit({}),lit('state'),st),lit('value'),evaluate_step(g(step,'value')))
        return {k:replace_return(v) for k,v in node.items()}
    if isinstance(node,list): return [replace_return(v) for v in node]
    return node
defs['steps']['body']=replace_return(defs['steps']['body'])
Path(__file__).with_name('semantics.json').write_text(json.dumps(defs,ensure_ascii=False,separators=(',',':'))+'\n')

# Validate all control branches before execution. Loops may execute zero times.
seqv,sv=V('sequence','step')
sc=var('scope')
sk=g(sv,'kind')
present=lambda k:has(sv,k)
nested=lambda k:call('valid_steps',g(sv,k),sc,dvar)
req=p('get',g(g(sc,'module'),'requires'),g(sv,'port'))
reqcontract=p('get',g(g(sc,'model'),'contracts'),req)
call_valid=bothkeys(present('port'),bothkeys(present('operation'),
    bothkeys(present('args'),bothkeys(present('bind'),
      call('contains',p('keys',g(reqcontract,'operations')),g(sv,'operation'))))))
step_valid=cond(eq(sk,lit('return')),present('value'),
    cond(eq(sk,lit('set')),bothkeys(present('target'),present('value')),
    cond(eq(sk,lit('call')),call_valid,
    cond(eq(sk,lit('if')),bothkeys(present('test'),bothkeys(nested('then'),nested('else'))),
    cond(eq(sk,lit('while')),bothkeys(present('test'),nested('body')),lit(False))))))
return_path=cond(eq(sk,lit('return')),lit(True),
    cond(eq(sk,lit('if')),bothkeys(call('returns',g(sv,'then')),call('returns',g(sv,'else'))),lit(False)))
defs.update({
 'valid_step':fn(['step','scope','defs'],step_valid),
 'valid_steps':fn(['sequence','scope','defs'],cond(eq(p('kind',seqv),lit('list')),
    cond(p('empty',seqv),lit(True),bothkeys(call('valid_step',p('head',seqv),sc,dvar),
                                        call('valid_steps',p('tail',seqv),sc,dvar))),lit(False))),
 'returns':fn(['sequence'],cond(p('empty',seqv),lit(False),
    let('step',p('head',seqv),cond(return_path,lit(True),call('returns',p('tail',seqv)))))),
 'valid_body':fn(['key','context','defs'],let('sequence',p('get',g(ctx,'bodies'),key),
    bothkeys(call('valid_steps',var('sequence'),g(ctx,'scope'),dvar),call('returns',var('sequence')))))
})
defs['valid_port']['body']=lets([
 ('endpoint_spec',endpoint_v),('contract_spec',contract_v),('body_spec',body_v)],
 bothkeys(same_keys(g(var('contract_spec'),'operations'),var('body_spec')),
          all_map(var('body_spec'),'valid_body',context(bodies=var('body_spec'),scope=ctx))))
Path(__file__).with_name('semantics.json').write_text(json.dumps(defs,ensure_ascii=False,separators=(',',':'))+'\n')
