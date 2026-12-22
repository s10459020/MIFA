"""Author the product's self-description."""
import json
from pathlib import Path
def lit(v):return dict(kind="literal",value=v)
def var(n):return dict(kind="var",name=n)
def get(x,k):return op("get",x,lit(k) if isinstance(k,str) else k)
def op(n,*a):return dict(kind="op",name=n,args=list(a))
def every(xs,n,p):return dict(kind="all",source=xs,name=n,test=p)
def record(**fields):return dict(kind="record",fields=fields)
def sig(inputs,result):return dict(inputs=inputs,result=result)
def behavior(inputs,result,nodes,entry="start",locals=None):
 return dict(inputs=inputs,result=result,entry=entry,locals=locals or {},nodes=nodes)
def ret(e):return dict(kind="return",value=e)
def module(types,provides,requires,behaviors,state=None):
 return dict(types=types,provides=provides,requires=requires,behaviors=behaviors,state=state or {})
M="Model::"
types={
 "System":{"fields":{"modules":"Map<"+M+"Module>","links":"List<"+M+"Link>"}},
 "Module":{"fields":{"types":"Map<"+M+"Type>","provides":"Map<"+M+"Interface>","requires":"Map<"+M+"Interface>","behaviors":"Map<"+M+"Behavior>","state":"Map<Text>"}},
 "Type":{"fields":{"fields?":"Map<Text>","values?":"List<Text>"}},
 "Interface":{"fields":{"operations":"Map<"+M+"Signature>"}},
 "Signature":{"fields":{"inputs":"Map<Text>","result":"Text"}},
 "Behavior":{"fields":{"inputs":"Map<Text>","result":"Text","entry":"Text","locals":"Map<Text>","nodes":"Map<"+M+"Node>"}},
 "Node":{"fields":{"kind":"Text","value?":M+"Expr","target?":"Text","next?":"Text","yes?":"Text","no?":"Text","port?":"Text","operation?":"Text","arguments?":"Map<"+M+"Expr>"}},
 "Expr":{"fields":{"kind":"Text","value?":"Any","name?":"Text","args?":"List<"+M+"Expr>","fields?":"Map<"+M+"Expr>","source?":M+"Expr","test?":M+"Expr"}},
 "Link":{"fields":{"consumer":"Text","require":"Text","provider":"Text","provide":"Text"}}
}
# Predicate expressions are executable descriptions of the product's own structure.
a=get(var("input"),"system");ms=get(a,"modules");m=var("m");mn=var("mn");n=var("n");b=var("b");bn=var("bn")
keys=lambda x:op("keys",x)
has=lambda x,k:op("has",x,k)
eq=lambda a,b:op("eq",a,b)
both=lambda *xs:op("and",*xs)
either=lambda *xs:op("or",*xs)
not_=lambda x:op("not",x)
node_ok=either(
 both(op("contains",lit(["return","fail"]),get(n,"kind")),has(n,lit("value"))),
 both(op("contains",lit(["let","set","call"]),get(n,"kind")),has(n,lit("next")),op("contains",keys(get(b,"nodes")),get(n,"next"))),
 both(eq(get(n,"kind"),lit("branch")),has(n,lit("yes")),has(n,lit("no")),
      op("contains",keys(get(b,"nodes")),get(n,"yes")),op("contains",keys(get(b,"nodes")),get(n,"no"))))
# Guards short circuit in the evaluator.
# Use nested quantifiers with named bindings for node validation.
behavior_ok=both(op("contains",keys(get(b,"nodes")),get(b,"entry")),
 every(op("values",get(b,"nodes")),"n",node_ok))
module_ok=both(
 every(op("values",get(m,"types")),"ty",either(
   both(has(var("ty"),lit("fields")),not_(has(var("ty"),lit("values")))),
   both(has(var("ty"),lit("values")),not_(has(var("ty"),lit("fields")))))),
 every(op("values",get(m,"behaviors")),"b",behavior_ok),
 every(keys(get(m,"provides")),"pn",
   every(keys(get(get(get(m,"provides"),var("pn")),"operations")),"on",
     both(has(get(m,"behaviors"),var("on")),
       eq(get(get(get(m,"behaviors"),var("on")),"inputs"),
          get(get(get(get(get(m,"provides"),var("pn")),"operations"),var("on")),"inputs")),
       eq(get(get(get(m,"behaviors"),var("on")),"result"),
          get(get(get(get(get(m,"provides"),var("pn")),"operations"),var("on")),"result"))))))
link=var("l");consumer=get(link,"consumer");provider=get(link,"provider")
cm=get(ms,consumer);pm=get(ms,provider)
req=get(get(cm,"requires"),get(link,"require"));pro=get(get(pm,"provides"),get(link,"provide"))
link_ok=both(has(ms,consumer),has(ms,provider),has(get(cm,"requires"),get(link,"require")),
 has(get(pm,"provides"),get(link,"provide")),eq(req,pro))
system_ok=both(every(op("values",ms),"m",module_ok),every(get(a,"links"),"l",link_ok),
 every(keys(ms),"mn",every(keys(get(get(ms,mn),"requires")),"rn",
  eq(dict(kind="count",source=get(a,"links"),name="edge",test=both(eq(get(var("edge"),"consumer"),mn),eq(get(var("edge"),"require"),var("rn")))),lit(1)))))
check=behavior({"system":"Model::System"},"Bool",{"start":ret(system_ok)})
model=module(types,{"Validation":{"operations":{"check":sig({"system":"Model::System"},"Bool")}}},
 {},{"check":check})
system={"modules":{"Model":model},"links":[]}
Path(__file__).with_name("product.json").write_text(json.dumps(system,ensure_ascii=False,indent=2)+"\n")
