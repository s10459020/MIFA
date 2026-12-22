"""Generate small models for execution-boundary experiments."""
import json
from pathlib import Path
def lit(v): return {'kind':'lit','value':v}
def var(n): return {'kind':'var','name':n}
def args(*xs): return {'kind':'arguments','items':list(xs)}
def prim(n,*xs): return {'kind':'prim','name':lit(n),'args':args(*xs)}
def call(n,*xs): return {'kind':'call','name':lit(n),'args':args(*xs)}
def cond(t,a,b): return {'kind':'if','test':t,'then':a,'else':b}
def get(x,k): return prim('get',x,lit(k))
def record(**fields):
    x=lit({})
    for k,v in fields.items(): x=prim('put',x,lit(k),v)
    return x
def fn(params,body): return {'params':params,'body':body}
s,e,r=map(var,['state','event','result'])
defs={
 'checked_amount_example':fn(['amount'],
   cond(prim('lt',var('amount'),lit(0)),record(ok=lit(False),error=lit('negative')),
        record(ok=lit(True),value=var('amount')))),
 'recover_example':fn(['result'],
   cond(get(r,'ok'),get(r,'value'),lit(0))),
 'enqueue_example':fn(['state','event'],
   record(total=get(s,'total'),queue=call('append',get(s,'queue'),prim('cons',e,lit([]))))),
 'consume_example':fn(['state'],
   cond(prim('empty',get(s,'queue')),record(done=lit(True),state=s),
     record(done=lit(False),state=record(
       total=prim('sub',get(s,'total'),prim('sub',lit(0),prim('head',get(s,'queue')))),
       queue=prim('tail',get(s,'queue')))))),
}
Path(__file__).with_name('boundaries.json').write_text(json.dumps(defs,separators=(',',':'))+'\n')
