"""Build the candidate's own L1 model and an independent inheritance example."""
import json
from pathlib import Path
D = Path(__file__).parent
def rec(**fields): return {"kind":"record","fields":fields}
def union(*types): return {"kind":"union","variants":list(types)}
def fn(inputs,result,*body): return {"inputs":inputs,"result":result,"requires":[],"ensures":[],"body":list(body),"redefines":[]}
def lit(x): return {"literal":x}
def var(x): return {"var":x}
def get(x,n): return {"get":[x,n]}
def op(n,*xs): return {"op":[n,list(xs)]}
def call(n,**args): return {"call":[n,args]}
def enum(t,v): return {"enum":[t,v]}
def ret(x): return {"return":x}
def module(parent,**components): return {"extends":parent,"components":components}
def component(types=None,functions=None): return {"types":types or {},"functions":functions or {}}
# The model describes the serialized structure of modules, expressions and statements.
T = {
 "System":rec(modules="Map<Meta.Module>"),
 "Module":rec(extends="List<Text>",components="Map<Meta.Component>"),
 "Component":rec(types="Map<Meta.TypeDefinition>",functions="Map<Meta.Function>"),
 "Function":rec(inputs="Map<Text>",result="Text",requires="List<Meta.Expression>",ensures="List<Meta.Expression>",body="List<Meta.Statement>",redefines="List<Text>"),
 "TypeKind":{"kind":"enum","values":["record","enum","enum_extension","union"],"open":False},
 "TypeDefinition":union("Meta.RecordType","Meta.EnumType","Meta.EnumExtension","Meta.UnionType"),
 "RecordType":rec(kind="Meta.TypeKind",fields="Map<Text>"),
 "EnumType":rec(kind="Meta.TypeKind",values="List<Text>",open="Bool"),
 "EnumExtension":rec(kind="Meta.TypeKind",values="List<Text>"),
 "UnionType":rec(kind="Meta.TypeKind",variants="List<Text>"),
 "Expression":union(*["Meta."+n for n in ("Literal","Variable","EnumValue","RecordValue","Field","Call","Operator","Every","Is","As","ListValue")]),
 "Literal":rec(literal="Any"),
 "Variable":rec(var="Text"),
 "EnumValue":rec(enum="Tuple<Text,Text>"),
 "RecordValue":rec(record="Tuple<Text,Map<Meta.Expression>>"),
 "Field":rec(get="Tuple<Meta.Expression,Text>"),
 "Call":rec(call="Tuple<Text,Map<Meta.Expression>>"),
 "Operator":rec(op="Tuple<Text,List<Meta.Expression>>"),
 "ListValue":rec(list="Tuple<Text,List<Meta.Expression>>"),
 "Every":rec(all="Tuple<Meta.Expression,Text,Meta.Expression>"),
 "Is":rec(**{"is":"Tuple<Meta.Expression,Text>"}),
 "As":rec(**{"as":"Tuple<Meta.Expression,Text>"}),
 "Statement":union("Meta.Let","Meta.Return","Meta.If"),
 "Let":rec(let="Tuple<Text,Meta.Expression>"),
 "Return":rec(**{"return":"Meta.Expression"}),
 "If":rec(**{"if":"Tuple<Meta.Expression,List<Meta.Statement>,List<Meta.Statement>>"})
}
# Structural validity is checked at the boundary by the interpreter. This function
# checks a semantic condition on the model using the same L1 function language.
mods = get(var("model"),"modules")
parents = get(var("m"),"extends")
check = op("unique",parents)
def is_type(x,t): return {"is":[x,t]}
def cast(x,t): return {"as":[x,t]}
def either(*xs): return op("or",*xs)
def both(*xs): return op("and",*xs)
def kind(x,k): return op("eq",get(x,"kind"),enum("Meta.TypeKind",k))
ty = var("t")
def variant(type_name,kind_name,extra=None):
 t = cast(ty,"Meta."+type_name)
 conditions = [is_type(ty,"Meta."+type_name),kind(t,kind_name)]
 if extra: conditions.append(extra(t))
 return both(*conditions)
type_ok = either(
 variant("RecordType","record"),
 variant("EnumType","enum",lambda t:op("unique",get(t,"values"))),
 variant("EnumExtension","enum_extension",lambda t:op("unique",get(t,"values"))),
 variant("UnionType","union",lambda t:op("unique",get(t,"variants"))))
component_ok = {"all":[op("values",get(var("c"),"types")),"t",type_ok]}
module_ok = both(check,{"all":[op("values",get(var("m"),"components")),"c",component_ok]})
check_all = {"all":[op("values",mods),"m",module_ok]}
# A path-local visited set detects cycles while allowing shared ancestors.
cursor, seen, model = var("cursor"), var("seen"), var("model")
current = op("at",mods,cursor)
next_parents = get(current,"extends")
walk = fn({"model":"Meta.System","cursor":"Text","seen":"List<Text>"},"Bool",
 {"if":[op("contains",seen,cursor),[ret(lit(False))],
  [{"if":[op("has",mods,cursor),[
    ret({"all":[next_parents,"parent",
       call("Meta.acyclic",model=model,cursor=var("parent"),seen=op("append",seen,cursor))]})],
    [ret(lit(False))]]}]]})
ancestry = {"all":[op("keys",mods),"cursor",
 call("Meta.acyclic",model=model,cursor=cursor,seen={"list":["Text",[]]})]}
meta_functions = {
 "acyclic":walk,
 "check":fn({"model":"Meta.System"},"Bool",ret(both(check_all,ancestry))),
 "component_count":fn({"module":"Meta.Module"},"Int",ret(op("len",get(var("module"),"components"))))
}
meta = module([], Meta=component(T,meta_functions))
base = module([], sys2=component(
 {"TaskType":{"kind":"enum","values":["RESEARCH"],"open":True},
  "Counter":rec(value="Int")},
 {"fun_add":fn({"x":"Int","y":"Int"},"Int",ret(op("add",var("x"),var("y")))),
  "echo_type":fn({"value":"sys2.TaskType"},"sys2.TaskType",ret(var("value"))),
  "is_research":fn({"value":"sys2.TaskType"},"Bool",ret(op("eq",var("value"),enum("sys2.TaskType","RESEARCH"))))}))
a = module(["Base"],
 sys1=component(functions={
  "fun_foo":fn({"x":"Int"},"Int",ret(op("add",var("x"),lit(1)))),
  "fun_bar":fn({"x":"Int"},"Int",ret(op("add",var("x"),lit(2))))}),
 sys2=component({"TaskType":{"kind":"enum_extension","values":["IMPLEMENTATION"]}}))
b = module(["Base"], sys2=component(
 {"TaskType":{"kind":"enum_extension","values":["REVIEW"]}},
 {"fun_add2":fn({"x":"Int","y":"Int"},"Int",ret(op("add",op("add",var("x"),var("y")),lit(2))))}))
c = module(["A","B"],
 sys2=component({"TaskType":{"kind":"enum_extension","values":["REPLAN"]}}),
 sys4=component(functions={
  "run":fn({"x":"Int","y":"Int","z":"Int"},"Int",
      {"let":["a",call("sys1.fun_foo",x=var("x"))]},
      {"let":["b",call("sys1.fun_bar",x=var("a"))]},
      {"let":["c",call("sys2.fun_add",x=var("b"),y=var("y"))]},
      ret(call("sys2.fun_add2",x=var("c"),y=var("z"))))}))
# An explicit state value can be transformed by a pure system function.
counter, delta, result = var("counter"), var("delta"), var("result")
advance = fn({"counter":"sys2.Counter","delta":"Int"},"sys2.Counter",
 ret({"record":["sys2.Counter",{"value":op("add",get(counter,"value"),delta)}]}))
advance["requires"] = [op("not",op("lt",delta,lit(0)))]
advance["ensures"] = [op("eq",get(result,"value"),op("add",get(counter,"value"),delta))]
base["components"]["sys2"]["functions"]["advance"] = advance
c["components"]["sys4"]["functions"]["advance"] = fn(
 {"counter":"sys2.Counter","delta":"Int"},"sys2.Counter",
 ret(call("sys2.advance",counter=counter,delta=delta)))
# Independent same-name functions require an explicit local redefinition.
contract_in = [op("not",op("lt",var("x"),lit(0)))]
contract_out = [op("not",op("lt",var("result"),lit(0)))]
def calc(value, sources=()):
 f=fn({"x":"Int"},"Int",ret(value))
 f["requires"]=contract_in
 f["ensures"]=contract_out
 f["redefines"]=list(sources)
 return f
ra=module([], math=component(functions={"calc":calc(var("x"))}))
rb=module([], math=component(functions={"calc":calc(op("add",var("x"),lit(1)))}))
rc=module(["A","B"],math=component(functions={
 "calc":calc(op("add",var("x"),lit(2)),["A","B"])}))
models = {"self":{"modules":{"L1":meta}},"example":{"modules":{"Base":base,"A":a,"B":b,"C":c}},
          "resolution":{"modules":{"A":ra,"B":rb,"C":rc}}}
for n,model in models.items():
 (D/(n+".json")).write_text(json.dumps(model,ensure_ascii=False,indent=2)+"\n")
