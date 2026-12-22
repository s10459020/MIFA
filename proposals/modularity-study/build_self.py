"""Generate research fixtures for the self-describing model."""
import json
from pathlib import Path
P=Path(__file__).parent

def field(t,optional=False):
    return {'type':t,**({'optional':True} if optional else {})}
def record(**fields): return {'fields':{k:field(*v) if isinstance(v,tuple) else field(v) for k,v in fields.items()}}
types={
 'Field':record(type='Text',optional=('Bool',True)),
 'Type':record(fields='Map<Core::Field>'),
 'Operation':record(inputs='Map<Text>',result='Text',pre=('Text',True),post=('Text',True)),
 'Transition':record(source='Text',operation='Text',target='Text'),
 'Protocol':record(initial='Text',transitions='List<Core::Transition>'),
 'Contract':record(state=('Map<Text>',True),operations='Map<Core::Operation>',protocol=('Core::Protocol',True)),
 'Endpoint':record(contract='Text',view=('Map<Text>',True)),
 'Step':record(kind='Text',target=('Text',True),value=('Text',True),args=('Map<Text>',True),bind=('Text',True)),
 'Behavior':record(steps='List<Core::Step>'),
 'Module':record(types=('Map<Core::Type>',True),contracts=('Map<Core::Contract>',True),
                 state=('Map<Text>',True),provides=('Map<Core::Endpoint>',True),requires=('Map<Text>',True),
                 behaviors=('Map<Core::Behavior>',True)),
 'Binding':record(consumer='Text',requires='Text',provider='Text',provides='Text'),
 'Model':record(modules='Map<Core::Module>',bindings='List<Core::Binding>')
}
self_model={'modules':{'Core':{'types':types}},'bindings':[]}
inventory={'state':{'stock':'Int'},'operations':{
 'open':{'inputs':{},'result':'Int','pre':'True','post':'result == 0 and after_stock == before_stock'},
 'reserve':{'inputs':{'qty':'Int'},'result':'Int','pre':'arg_qty >= 1 and arg_qty <= before_stock',
            'post':'result == arg_qty and after_stock == before_stock - arg_qty'},
 'close':{'inputs':{},'result':'Int','pre':'True','post':'result == 0 and after_stock == before_stock'}},
 'protocol':{'initial':'closed','transitions':[
 {'source':'closed','operation':'open','target':'open'},
 {'source':'open','operation':'reserve','target':'open'},
 {'source':'open','operation':'close','target':'closed'}]}}
def ret(v): return {'kind':'return','value':v}
def call(op,args,bind): return {'kind':'call','target':'inventory.'+op,'args':args,'bind':bind}
actual={'modules':{
 'Stock':{'state':{'stock':'Int'},'contracts':{'Inventory':inventory},
          'provides':{'inventory':{'contract':'Stock::Inventory','view':{'stock':'stock'}}},
          'behaviors':{
              'inventory.open':{'steps':[ret('0')]},
              'inventory.reserve':{'steps':[{'kind':'set','target':'stock','value':'local_stock - arg_qty'},ret('arg_qty')]},
              'inventory.close':{'steps':[ret('0')]}}},
 'Order':{'contracts':{'OrderAPI':{'operations':{'buy':{
              'inputs':{'qty':'Int'},'result':'Int','pre':'arg_qty >= 1','post':'result == arg_qty'}}}},
          'provides':{'order':{'contract':'Order::OrderAPI'}},
          'requires':{'inventory':'Stock::Inventory'},
          'behaviors':{'order.buy':{'steps':[call('open',{},'opened'),call('reserve',{'qty':'arg_qty'},'reserved'),
                                             call('close',{},'closed'),ret('var_reserved')]}}}},
 'bindings':[{'consumer':'Order','requires':'inventory','provider':'Stock','provides':'inventory'}]}
for name,value in [('self-model.json',self_model),('formation-model.json',actual)]:
 (P/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
