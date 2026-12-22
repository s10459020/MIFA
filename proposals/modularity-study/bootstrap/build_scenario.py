"""Build an executable module scenario and its contract predicates."""
import json
from pathlib import Path
from build_semantics import lit,var,p,call,g,cond,fn,put
before,args,after,result=map(var,['before','args','after','result'])
qty=g(args,'qty'); stock=g(before,'stock')
both=lambda a,b:cond(a,b,lit(False))
predicates={
 'always':fn(['before','args'],lit(True)),
 'zero':fn(['before','args','after','result'],p('eq',result,lit(0))),
 'reserve_pre':fn(['before','args'],both(p('lt',lit(0),qty),both(p('lt',qty,lit(3)),p('lt',p('sub',stock,qty),lit(1))))) ,
}
# Use equality to express stock >= qty without adding a primitive.
nonnegative=lambda x:cond(p('lt',x,lit(0)),lit(False),lit(True))
predicates['reserve_pre']=fn(['before','args'],both(p('lt',lit(0),qty),
    both(p('lt',qty,lit(3)),nonnegative(p('sub',stock,qty)))))
predicates['zero']=fn(['before','args','after','result'],
    both(p('eq',result,lit(0)),p('eq',g(after,'stock'),stock)))
predicates['reserve_post']=fn(['before','args','after','result'],
    both(p('eq',result,qty),p('eq',g(after,'stock'),p('sub',stock,qty))))
predicates['buy_pre']=fn(['before','args'],both(p('lt',lit(0),qty),p('lt',qty,lit(3))))
predicates['buy_post']=fn(['before','args','after','result'],p('eq',result,qty))
ret=lambda v:{'kind':'return','value':v}
call_step=lambda op,a,bind:{'kind':'call','port':'inventory','operation':op,'args':a,'bind':bind}
qty_expr=g(var('args'),'qty')
argmap=put(lit({}),lit('qty'),qty_expr)
scenario={
 'model':{
  'contracts':{
   'Inventory':{'operations':{
    'open':{'pre':'always','post':'zero'},
    'reserve':{'pre':'reserve_pre','post':'reserve_post'},
    'close':{'pre':'always','post':'zero'}},
    'initial':'closed','transitions':{'closed':{'open':'open'},'open':{'reserve':'open','close':'closed'}}},
   'Order':{'operations':{'buy':{'pre':'buy_pre','post':'buy_post'}},
            'initial':'ready','transitions':{'ready':{'buy':'ready'}}}},
  'modules':{
   'Stock':{'provides':{'inventory':{'contract':'Inventory','view':{'stock':'stock'}}},
            'requires':{},'bodies':{'inventory':{
              'open':[ret(lit(0))],
              'reserve':[{'kind':'set','target':'stock','value':p('sub',g(var('local'),'stock'),qty_expr)},ret(qty_expr)],
              'close':[ret(lit(0))]}}},
   'Order':{'provides':{'order':{'contract':'Order','view':{}}},
            'requires':{'inventory':'Inventory'},
            'bodies':{'order':{'buy':[call_step('open',lit({}),'opened'),
                call_step('reserve',argmap,'reserved'),call_step('close',lit({}),'closed'),
                ret(g(var('vars'),'reserved'))]}}}},
  'bindings':{'Stock':{},'Order':{'inventory':{'module':'Stock','port':'inventory'}}}},
 'state':{'data':{'Stock':{'stock':2},'Order':{}},
          'sessions':{'Stock':{'inventory':'closed'},'Order':{'order':'ready'}}},
 'predicates':predicates
}
Path(__file__).with_name('scenario.json').write_text(json.dumps(scenario,ensure_ascii=False,indent=2)+'\n')
