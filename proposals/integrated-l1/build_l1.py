"""Author the self-describing L1 model. No generated file is read during execution."""
import json
from pathlib import Path
from ast_tools import *
def rec(**fields): return {"kind":"record","fields":{k:{"type":v,"optional":False} for k,v in fields.items()}}
def seq(t): return {"kind":"list","item":t}
def mp(t): return {"kind":"map","item":t}
def enum(*v): return {"kind":"enum","values":list(v)}
def union(*v): return {"kind":"union","options":list(v)}
types={}
types.update({
 "Field":rec(type="Type",optional="Bool"),
 "RecordType":rec(kind=enum("record"),fields=mp("Field")),
 "ListType":rec(kind=enum("list"),item="Type"),
 "MapType":rec(kind=enum("map"),item="Type"),
 "EnumType":rec(kind=enum("enum"),values=seq("Any")),
 "UnionType":rec(kind=enum("union"),options=seq("Type")),
 "Type":union("Text","RecordType","ListType","MapType","EnumType","UnionType"),
 "Literal":rec(kind=enum("lit"),value="Any"),
 "Variable":rec(kind=enum("var"),name="Text"),
 "Let":rec(kind=enum("let"),name="Text",value="Expr",body="Expr"),
 "If":rec(kind=enum("if"),test="Expr",then="Expr",**{"else":"Expr"}),
 "Arguments":rec(kind=enum("arguments"),items=seq("Expr")),
 "Call":rec(kind=enum("call","prim"),name="Expr",args="Expr"),
 "Expr":union("Literal","Variable","Let","If","Arguments","Call"),
 "Function":rec(params=seq("Text"),body="Expr"),
 "Signature":rec(parameters=seq("Text"),result="Text"),
 "Model":rec(name="Text",types=mp("Type"),functions=mp("Function"),primitives=mp("Signature")),
})
# Structural validation is itself expressed in the same language as L2 programs.
v,t,ts=V("value"),V("type"),V("types")
k=P("kind",t)
kind=lambda x,y:P("eq",P("kind",x),L(y))
eq=lambda a,b:P("eq",a,b)
has=lambda x,key:C("contains",P("keys",x),key)
g=lambda x,key:P("get",x,key)
items=V("items")
func={}
func["contains"]=F(["items","item"],I(P("empty",items),L(False),
 I(eq(P("head",items),V("item")),L(True),C("contains",P("tail",items),V("item")))))
def choose(cases, default):
    for test, body in reversed(cases): default=I(test,body,default)
    return default
primitive_cases=[(eq(t,L("Any")),L(True)),(eq(t,L("Text")),kind(v,"text")),
 (eq(t,L("Bool")),kind(v,"bool")),(eq(t,L("Int")),kind(v,"int")),(eq(t,L("Float")),kind(v,"float")),
 (eq(t,L("Null")),kind(v,"null"))]
text_type=choose(primitive_cases,I(has(ts,t),C("valid",v,g(ts,t),ts),L(False)))
record=I(kind(v,"map"),AND(C("valid_fields",P("keys",G(t,"fields")),v,G(t,"fields"),ts),
                          C("known_fields",P("keys",v),G(t,"fields"))),L(False))
descriptor=choose([
 (eq(G(t,"kind"),L("record")),record),
 (eq(G(t,"kind"),L("list")),I(kind(v,"list"),C("valid_list",v,G(t,"item"),ts),L(False))),
 (eq(G(t,"kind"),L("map")),I(kind(v,"map"),C("valid_map",P("keys",v),v,G(t,"item"),ts),L(False))),
 (eq(G(t,"kind"),L("enum")),C("contains",G(t,"values"),v)),
 (eq(G(t,"kind"),L("union")),C("valid_union",G(t,"options"),v,ts))
],L(False))
func["valid"]=F(["value","type","types"],I(kind(t,"text"),text_type,
 I(kind(t,"map"),I(has(t,L("kind")),descriptor,L(False)),L(False))))
func["valid_list"]=F(["items","type","types"],I(P("empty",items),L(True),
 AND(C("valid",P("head",items),t,ts),C("valid_list",P("tail",items),t,ts))))
func["valid_map"]=F(["items","value","type","types"],I(P("empty",items),L(True),
 B("key",P("head",items),AND(C("valid",g(v,V("key")),t,ts),
 C("valid_map",P("tail",items),v,t,ts)))))
func["known_fields"]=F(["items","fields"],I(P("empty",items),L(True),
 AND(has(V("fields"),P("head",items)),C("known_fields",P("tail",items),V("fields")))))
field=V("field"); key=V("key")
field_check=I(has(v,key),C("valid",g(v,key),G(field,"type"),ts),G(field,"optional"))
remaining=C("valid_fields",P("tail",items),v,V("fields"),ts)
func["valid_fields"]=F(["items","value","fields","types"],
 I(P("empty",items),L(True),B("key",P("head",items),
 B("field",g(V("fields"),key),AND(field_check,remaining)))))
func["valid_union"]=F(["items","value","types"],I(P("empty",items),L(False),
 OR(C("valid",v,P("head",items),ts),C("valid_union",P("tail",items),v,ts))))
func["validate"]=F(["model"],C("valid",V("model"),L("Model"),G(V("model"),"types")))
# Types are structural. Reference existence and program checks are performed separately.
signatures={
 "kind":(["Any"],"Text"),"get":(["Map","Text"],"Any"),"put":(["Map","Text","Any"],"Map"),
 "keys":(["Map"],"List"),"empty":(["Collection"],"Bool"),"head":(["List"],"Any"),
 "tail":(["List"],"List"),"cons":(["Any","List"],"List"),"eq":(["Any","Any"],"Bool"),
 "sub":(["Int","Int"],"Int"),"lt":(["Int","Int"],"Bool"),"fail":(["Text"],"Never"),
}
# Graph operations are the explicit host boundary for executable domain models.
for n,p,r in [
 ("graph_get",["Graph","Ref","Text"],"Any"),("graph_create",["Graph","Text","Map"],"Graph"),
 ("graph_set",["Graph","Ref","Text","Any"],"Graph"),("graph_delete",["Graph","Ref"],"Graph"),
 ("graph_link",["Graph","Text","Ref","Ref"],"Graph"),("graph_unlink",["Graph","Text","Ref","Ref"],"Graph"),
 ("graph_neighbors",["Graph","Text","Ref"],"List"),("graph_count",["Graph","Text"],"Int"),
 ("graph_acyclic",["Graph","Text"],"Bool"),("graph_unique",["Graph","Text"],"Bool"),
 ("nonblank",["Text"],"Bool"),("merge",["TextOrNull","Text"],"TextOrNull"),
 ("percent",["Int","Int"],"NumberOrNull"),("graph_collection",["Graph","Text"],"List"),
]: signatures[n]=(p,r)
model={"name":"MIFA","types":types,"functions":func,
       "primitives":{n:{"parameters":p,"result":r} for n,(p,r) in signatures.items()}}
Path(__file__).with_name("l1.json").write_text(json.dumps(model,ensure_ascii=False,indent=2)+"\n")
# The evaluator and its static checks are ordinary model functions.
types["IntMinType"]=rec(kind=enum("int_min"),minimum="Int")
types["NonblankType"]=rec(kind=enum("nonblank"))
types["NonemptyType"]=rec(kind=enum("nonempty"))
types["Type"]["options"] += ["IntMinType","NonblankType","NonemptyType"]
types["Model"]["fields"]["modules"]={"type":mp("Module"),"optional":True}
types["Module"]=rec(parents=seq("Text"),operations=mp("Operation"),elements=seq("Text"),relations=mp("Relation"),rules=seq("Text"))
types["FlowNode"]=rec(id="Text",kind=enum("read","decision","call","end"),name="Text")
for k,t in {"sources":seq("Text"),"scope":"Text","next":"Text","branches":mp("Text"),
            "allowed":seq("Text"),"success":"Text","failure":"Text","result":"Text",
            "description":"Text","compiled_conditions":mp("Text"),"selector":"Text"}.items():
    types["FlowNode"]["fields"][k]={"type":t,"optional":True}
types["Flow"]=rec(entry="Text",steps=seq("FlowNode"))
types["Operation"]=rec(name="Text",description="Text",inputs=mp("Type"),result="Type",mode=enum("command","query","flow","function"),function="Text",flow=union("Flow","Null"),flow_only="Bool")
types["Procedure"]=rec(purpose="Text",steps=seq("Text"))
types["EntryPolicy"]=rec(element="Text",attribute="Text",input="Text",cases=mp(seq("Text")))
types["Model"]["fields"]["entry"]={"type":seq("EntryPolicy"),"optional":True}
types["Relation"]=rec(source="Text",target="Text",source_min="Int",source_max=union("Int","Null"),target_min="Int",target_max=union("Int","Null"))
# Relation descriptors are metadata, with explicit cardinality bounds.
signatures.update({"size":(["Collection"],"Int"),"apply_primitive":(["Text","List"],"Any")})
model["primitives"].update({n:{"parameters":p,"result":r} for n,(p,r) in signatures.items()})
# Add two scalar refinements to the structural validator.
old_valid=func["valid"]["body"]
# Replace descriptor dispatcher by wrapping the existing function.
func["valid_base"]=func["valid"]
t=V("type")
scalar=I(eq(G(t,"kind"),L("int_min")),AND(kind(v,"int"),I(P("lt",v,G(t,"minimum")),L(False),L(True))),
 I(eq(G(t,"kind"),L("nonblank")),AND(kind(v,"text"),P("nonblank",v)),C("valid_base",v,t,ts)))
scalar=I(eq(G(t,"kind"),L("nonempty")),AND(kind(v,"text"),I(eq(P("size",v),L(0)),L(False),L(True))),scalar)
func["valid"]=F(["value","type","types"],I(kind(t,"map"),I(has(t,L("kind")),scalar,L(False)),C("valid_base",v,t,ts)))
# A self-interpreter for the same expression language.
n,e,d=V("node"),V("env"),V("defs")
ev=lambda x,env=e:C("eval",x,env,d)
name=G(n,"name")
which=lambda s:eq(G(n,"kind"),L(s))
choose_eval=[
 (which("lit"),G(n,"value")),
 (which("var"),g(e,name)),
 (which("let"),C("eval",G(n,"body"),P("put",e,name,ev(G(n,"value"))),d)),
 (which("if"),I(ev(G(n,"test")),ev(G(n,"then")),ev(G(n,"else")))),
 (which("arguments"),C("eval_list",G(n,"items"),e,d)),
 (which("call"),C("dispatch",ev(name),ev(G(n,"args")),d)),
 (which("prim"),P("apply_primitive",ev(name),ev(G(n,"args"))))]
func["eval"]=F(["node","env","defs"],choose(choose_eval,P("fail",L("unknown expression"))))
func["eval_list"]=F(["items","env","defs"],I(P("empty",items),L([]),
 P("cons",ev(P("head",items)),C("eval_list",P("tail",items),e,d))))
func["bind"]=F(["params","values"],I(P("empty",V("params")),
 I(P("empty",V("values")),L({}),P("fail",L("arity"))),
 I(P("empty",V("values")),P("fail",L("arity")),
 P("put",C("bind",P("tail",V("params")),P("tail",V("values"))),P("head",V("params")),P("head",V("values"))))))
func["dispatch"]=F(["name","values","defs"],B("function",g(d,V("name")),
 C("eval",G(V("function"),"body"),C("bind",G(V("function"),"params"),V("values")),d)))
# Static checking examines every branch, including unreachable branches.
scope,pr=V("scope"),V("primitives")
ve=lambda x,s=scope:C("valid_expr",x,s,d,pr)
call_name=G(G(n,"name"),"value")
arg=G(n,"args")
call_check=lambda table,params:AND(eq(G(G(n,"name"),"kind"),L("lit")),
 AND(C("contains",P("keys",table),call_name),
 AND(eq(G(arg,"kind"),L("arguments")),
 AND(eq(P("size",G(arg,"items")),P("size",params)),ve(arg)))))
# Guard name access until the name node is known to be a literal.
def check_call(table,field):
 return AND(eq(G(G(n,"name"),"kind"),L("lit")),
  B("callee",call_name,AND(C("contains",P("keys",table),V("callee")),
   B("signature",g(table,V("callee")),AND(eq(G(arg,"kind"),L("arguments")),
    AND(eq(P("size",G(arg,"items")),P("size",G(V("signature"),field))),ve(arg)))))))
expr_cases=[
 (which("lit"),L(True)),
 (which("var"),C("contains",scope,name)),
 (which("let"),AND(ve(G(n,"value")),ve(G(n,"body"),P("cons",name,scope)))),
 (which("if"),AND(ve(G(n,"test")),AND(ve(G(n,"then")),ve(G(n,"else"))))),
 (which("arguments"),C("valid_exprs",G(n,"items"),scope,d,pr)),
 (which("call"),check_call(d,"params")),
 (which("prim"),check_call(pr,"parameters"))]
func["valid_expr"]=F(["node","scope","defs","primitives"],choose(expr_cases,L(False)))
func["valid_exprs"]=F(["items","scope","defs","primitives"],I(P("empty",items),L(True),
 AND(ve(P("head",items)),C("valid_exprs",P("tail",items),scope,d,pr))))
func["unique_names"]=F(["items"],I(P("empty",items),L(True),
 AND(I(C("contains",P("tail",items),P("head",items)),L(False),L(True)),C("unique_names",P("tail",items)))))
func["valid_functions"]=F(["names","defs","primitives"],I(P("empty",V("names")),L(True),
 B("f",g(d,P("head",V("names"))),
 AND(C("unique_names",G(V("f"),"params")),
 AND(C("valid_expr",G(V("f"),"body"),G(V("f"),"params"),d,pr),
 C("valid_functions",P("tail",V("names")),d,pr))))))
func["validate_model"]=F(["model"],AND(C("validate",V("model")),
 C("valid_functions",P("keys",G(V("model"),"functions")),G(V("model"),"functions"),G(V("model"),"primitives"))))
model["functions"]=func
Path(__file__).with_name("l1.json").write_text(json.dumps(model,ensure_ascii=False,indent=2)+"\n")
# Catalog and type-reference validation also execute in the model language.
seqv=V("items"); typesv=V("types"); mods=V("modules"); fieldv=V("field")
func["append"]=F(["items","other"],I(P("empty",seqv),V("other"),
 P("cons",P("head",seqv),C("append",P("tail",seqv),V("other")))))
func["subset"]=F(["items","other"],I(P("empty",seqv),L(True),
 AND(C("contains",V("other"),P("head",seqv)),C("subset",P("tail",seqv),V("other")))))
func["collect"]=F(["names","modules","field"],I(P("empty",V("names")),L([]),
 C("append",g(g(mods,P("head",V("names"))),fieldv),
 C("collect",P("tail",V("names")),mods,fieldv))))
func["valid_type_fields"]=F(["items","fields","types"],I(P("empty",seqv),L(True),
 AND(C("valid_type_spec",G(g(V("fields"),P("head",seqv)),"type"),typesv),
 C("valid_type_fields",P("tail",seqv),V("fields"),typesv))))
func["valid_type_options"]=F(["items","types"],I(P("empty",seqv),L(True),
 AND(C("valid_type_spec",P("head",seqv),typesv),C("valid_type_options",P("tail",seqv),typesv))))
builtin=L(["Any","Text","Bool","Int","Float","Null"])
typecases=[
 (eq(G(t,"kind"),L("record")),C("valid_type_fields",P("keys",G(t,"fields")),G(t,"fields"),typesv)),
 (eq(G(t,"kind"),L("list")),C("valid_type_spec",G(t,"item"),typesv)),
 (eq(G(t,"kind"),L("map")),C("valid_type_spec",G(t,"item"),typesv)),
 (eq(G(t,"kind"),L("union")),C("valid_type_options",G(t,"options"),typesv)),
 (eq(G(t,"kind"),L("enum")),L(True)),
 (eq(G(t,"kind"),L("int_min")),L(True)),
 (eq(G(t,"kind"),L("nonblank")),L(True)),
 (eq(G(t,"kind"),L("nonempty")),L(True))]
func["valid_type_spec"]=F(["type","types"],I(kind(t,"text"),
 OR(C("contains",builtin,t),C("contains",P("keys",typesv),t)),
 I(kind(t,"map"),choose(typecases,L(False)),L(False))))
func["valid_type_names"]=F(["names","types"],I(P("empty",V("names")),L(True),
 AND(C("valid_type_spec",g(typesv,P("head",V("names"))),typesv),
 C("valid_type_names",P("tail",V("names")),typesv))))
func["parent_path"]=F(["name","modules","path"],I(has(mods,V("name")),
 I(C("contains",V("path"),V("name")),L(False),
 C("parent_paths",G(g(mods,V("name")),"parents"),mods,P("cons",V("name"),V("path")))),L(False)))
func["parent_paths"]=F(["items","modules","path"],I(P("empty",seqv),L(True),
 AND(C("parent_path",P("head",seqv),mods,V("path")),C("parent_paths",P("tail",seqv),mods,V("path")))))
func["valid_parents"]=F(["names","modules"],I(P("empty",V("names")),L(True),
 AND(C("parent_path",P("head",V("names")),mods,L([])),C("valid_parents",P("tail",V("names")),mods))))
owned_types=C("collect",P("keys",mods),mods,L("elements"))
owned_funcs=C("collect",P("keys",mods),mods,L("functions"))
def every_condition(xs):
    out=L(True)
    for x in reversed(xs):out=AND(x,out)
    return out
catalog_checks=every_condition([
 C("unique_names",owned_types),C("unique_names",owned_funcs),
 C("subset",P("keys",typesv),owned_types),C("subset",owned_types,P("keys",typesv)),
 C("subset",P("keys",G(V("model"),"functions")),owned_funcs),C("subset",owned_funcs,P("keys",G(V("model"),"functions"))),
 C("valid_type_names",P("keys",typesv),typesv),C("valid_parents",P("keys",mods),mods)])
func["valid_catalog"]=F(["model"],B("modules",G(V("model"),"modules"),
 B("types",G(V("model"),"types"),catalog_checks)))
func["validate_program"]=func["validate_model"]
func["validate_model"]=F(["model"],AND(C("validate_program",V("model")),
 I(has(V("model"),L("modules")),C("valid_catalog",V("model")),L(True))))
model["functions"]=func
Path(__file__).with_name("l1.json").write_text(json.dumps(model,ensure_ascii=False,indent=2)+"\n")
