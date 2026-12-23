import json
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
import reader
from system import System, ModelError
from document import read as read_document
from audit import audit
from execution_trace import TracedSystem, markdown

D=Path(__file__).parent
def read(n):
 path = D/"self.yaml" if n=="self" else D/"tests"/"fixtures"/(n+".json")
 return read_document(path)
def fn(inputs,result,*body,redefines=(),requires=(),ensures=()):
    return dict(inputs=inputs,result=result,body=list(body),redefines=list(redefines),
                requires=list(requires),ensures=list(ensures))
def lit(v): return {"literal":v}
def var(v): return {"var":v}
def ret(v): return {"return":v}
def op(n,*xs): return {"op":[n,list(xs)]}
def call(p,**kw): return {"call":[p,kw]}
def mod(parents=(),types=None,functions=None):
    return {"extends":list(parents),"components":{"sys":{"types":types or {},"functions":functions or {}}}}
def constant(n,**kw): return fn({},"Int",ret(lit(n)),**kw)

class FormationTests(unittest.TestCase):
 def setUp(self): self.mods=read("example")["modules"]
 def form(self,m="C"): return System(self.mods,m)
 def test_all_modules_form_independently(self):
  for m in self.mods: self.assertEqual(self.form(m).selected,m)
 def test_common_ancestor_once(self):
  s=self.form();self.assertEqual(s.lineage.count("Base"),1)
  self.assertEqual(s.origins["functions","sys2.fun_add"],"Base")
 def test_multiple_sources_run(self):
  self.assertEqual(self.form().call("sys4.run",dict(x=1,y=2,z=3)),11)
 def test_reader_uses_direct_edges(self):
  with patch("reader.svg",side_effect=lambda lines:"\n".join(lines)):
   graph=reader.ancestry(self.form())
  for a,b in [("C","A"),("C","B"),("A","Base"),("B","Base")]:
   self.assertIn('"'+a+'" -> "'+b+'"',graph)
  self.assertNotIn('"B" -> "A"',graph)
 def test_execution_trace(self):
  s=TracedSystem(self.mods,"C")
  self.assertEqual(s.call("sys4.run",dict(x=1,y=2,z=3)),11)
  calls=[e["path"] for e in s.events if e["kind"]=="call"]
  self.assertEqual(calls,["sys4.run","sys1.fun_foo","sys1.fun_bar","sys2.fun_add","sys2.fun_add2"])
  self.assertEqual(s.events[-1]["result"],11)
  self.assertIn("sequenceDiagram",markdown(s.events))
 def test_trace_error_and_stack_cleanup(self):
  s=TracedSystem(self.mods,"C")
  with self.assertRaisesRegex(ModelError,"precondition"):s.call("sys4.advance",dict(counter={"value":1},delta=-1))
  self.assertEqual(s.stack,[]);self.assertEqual(s.events[-1]["kind"],"error")
 def test_resolution_model(self):
  modules=read("resolution")["modules"];c=System(modules,"C")
  self.assertEqual(c.call("math.calc",{"x":2}),4)
  for source in ("A","B"):
   result=audit(System(modules,source),c,"math.calc",{"x":[-1,0,2]})
   self.assertEqual((result["status"],result["accepted"],result["skipped"]),("PASS_FINITE",2,1))
 def test_source_isolation(self):
  with self.assertRaisesRegex(ModelError,"unknown functions"):
   self.form("A").call("sys2.fun_add2",dict(x=1,y=2))
 def test_all_four_node_dags(self):
  names=["M0","M1","M2","M3"]
  edges=[(i,j) for i in range(4) for j in range(i)]
  for mask in range(1<<len(edges)):
   parents={i:[] for i in range(4)}
   for bit,(i,j) in enumerate(edges):
    if mask & (1<<bit):parents[i].append(j)
   self.mods={names[i]:mod([names[j] for j in parents[i]],functions={"f"+str(i):constant(i)}) for i in range(4)}
   reachable={3};todo=[3]
   while todo:
    for j in parents[todo.pop()]:
     if j not in reachable:reachable.add(j);todo.append(j)
   formed=self.form("M3")
   self.assertEqual(set(formed.lineage),{names[i] for i in reachable})
   for i in reachable:self.assertEqual(formed.call("sys.f"+str(i),{}),i)
   for m in self.mods.values():m["extends"].reverse()
   self.assertEqual(formed.components,self.form("M3").components)
 def test_redefined_contract_still_runs(self):
  self.mods={"A":mod(functions={"f":constant(1,ensures=[op("lt",lit(0),var("result"))])}),
   "C":mod(["A"],functions={"f":constant(-1,redefines=["A"],ensures=[op("lt",lit(0),var("result"))])})}
  with self.assertRaisesRegex(ModelError,"postcondition"):self.form().call("sys.f",{})
 def test_independent_roots(self):
  self.mods={"A":mod(functions={"one":constant(1)}),"B":mod(functions={"two":constant(2)}),
             "C":mod(["A","B"],functions={"sum":fn({},"Int",ret(op("add",call("sys.one"),call("sys.two"))))})}
  self.assertEqual(self.form().call("sys.sum",{}),3)
 def test_parent_order_irrelevant(self):
  a=self.form();self.mods["C"]["extends"].reverse();b=self.form()
  self.assertEqual(a.components,b.components);self.assertEqual(a.enum_origins,b.enum_origins)
 def test_no_mutation_of_sources(self):
  before=deepcopy(self.mods);self.form();self.assertEqual(self.mods,before)
 def test_enum_merge_and_provenance(self):
  s=self.form()
  self.assertEqual(s.enum_origins["sys2.TaskType"],
   {"RESEARCH":"Base","IMPLEMENTATION":"A","REVIEW":"B","REPLAN":"C"})
  self.assertEqual(s.call("sys2.echo_type",dict(value="RESEARCH")),"RESEARCH")
  with self.assertRaisesRegex(ModelError,"input domain"):
   s.call("sys2.echo_type",dict(value="REVIEW"))
 def test_parent_enum_is_unchanged(self):
  with self.assertRaisesRegex(ModelError,"input type"):self.form("A").call("sys2.echo_type",dict(value="REVIEW"))
 def test_inherited_predicate(self):
  self.assertTrue(self.form().call("sys2.is_research",dict(value="RESEARCH")))
  with self.assertRaisesRegex(ModelError,"input domain"):
   self.form().call("sys2.is_research",dict(value="REPLAN"))
 def test_shared_extension_deduplicated(self):
  self.mods["D"]=dict(extends=["C","A"],components={})
  s=self.form("D");self.assertEqual(s.enum_origins["sys2.TaskType"]["IMPLEMENTATION"],"A")
 def test_same_value_independent_extensions_conflict(self):
  self.mods["B"]["components"]["sys2"]["types"]["TaskType"]["values"].append("IMPLEMENTATION")
  with self.assertRaisesRegex(ModelError,"enum value conflict"):self.form()
 def test_closed_enum_extension_rejected(self):
  self.mods["Base"]["components"]["sys2"]["types"]["TaskType"]["open"]=False
  with self.assertRaisesRegex(ModelError,"duplicate type"):self.form()
 def test_duplicate_local_enum_value(self):
  self.mods["C"]["components"]["sys2"]["types"]["TaskType"]["values"]=["REVIEW"]
  with self.assertRaisesRegex(ModelError,"duplicate enum value"):self.form()
 def test_extension_without_definition(self):
  self.mods["C"]["components"]["sys2"]["types"]["Missing"]={"kind":"enum_extension","values":["X"]}
  with self.assertRaisesRegex(ModelError,"missing enum"):self.form()
 def test_type_collision(self):
  self.mods={"A":mod(types={"T":{"kind":"record","fields":{"n":"Int"}}}),
   "B":mod(types={"T":{"kind":"record","fields":{"n":"Int"}}}),"C":mod(["A","B"])}
  with self.assertRaisesRegex(ModelError,"type conflict"):self.form()
 def test_function_collision_even_identical(self):
  self.mods={"A":mod(functions={"f":constant(1)}),"B":mod(functions={"f":constant(1)}),"C":mod(["A","B"])}
  with self.assertRaisesRegex(ModelError,"function conflict"):self.form()
 def test_explicit_resolution(self):
  self.mods={"A":mod(functions={"f":constant(1)}),"B":mod(functions={"f":constant(2)}),
             "C":mod(["A","B"],functions={"f":constant(3,redefines=["A","B"])})}
  self.assertEqual(self.form().call("sys.f",{}),3)
  self.assertEqual(self.form("A").call("sys.f",{}),1)
 def test_incomplete_redefinition_rejected(self):
  self.mods={"A":mod(functions={"f":constant(1)}),"B":mod(functions={"f":constant(2)}),
             "C":mod(["A","B"],functions={"f":constant(3,redefines=["A"])})}
  with self.assertRaisesRegex(ModelError,"explicit redefinition"):self.form()
 def test_spurious_redefinition_rejected(self):
  self.mods={"C":mod(functions={"f":constant(1,redefines=["Missing"])})}
  with self.assertRaisesRegex(ModelError,"explicit redefinition"):self.form()
 def test_contract_change_rejected(self):
  self.mods={"A":mod(functions={"f":constant(1)}),
    "C":mod(["A"],functions={"f":constant(2,redefines=["A"],requires=[lit(True)])})}
  with self.assertRaisesRegex(ModelError,"incompatible redefinition"):self.form()
 def test_signature_change_rejected(self):
  self.mods={"A":mod(functions={"f":constant(1)}),
    "C":mod(["A"],functions={"f":fn({"x":"Int"},"Int",ret(var("x")),redefines=["A"])})}
  with self.assertRaisesRegex(ModelError,"incompatible redefinition"):self.form()
 def test_override_dominates_shared_ancestor(self):
  self.mods={"Root":mod(functions={"f":constant(1),"g":fn({},"Int",ret(call("sys.f")))}),
    "A":mod(["Root"],functions={"f":constant(2,redefines=["Root"])}),
    "B":mod(["Root"]),"C":mod(["A","B"])}
  self.assertEqual(self.form().call("sys.g",{}),2)
  self.assertEqual(self.form("B").call("sys.g",{}),1)
 def test_competing_overrides_need_resolution(self):
  self.mods={"Root":mod(functions={"f":constant(1)}),
   "A":mod(["Root"],functions={"f":constant(2,redefines=["Root"])}),
   "B":mod(["Root"],functions={"f":constant(3,redefines=["Root"])}),"C":mod(["A","B"])}
  with self.assertRaisesRegex(ModelError,"function conflict"):self.form()
  self.mods["C"]=mod(["A","B"],functions={"f":constant(4,redefines=["A","B"])})
  self.assertEqual(self.form().call("sys.f",{}),4)
 def test_transitive_redefinition(self):
  self.mods={"Root":mod(functions={"f":constant(1)}),
   "A":mod(["Root"],functions={"f":constant(2,redefines=["Root"])}),
   "B":mod(["A"],functions={"f":constant(3,redefines=["A"])}),"C":mod(["Root","B"])}
  self.assertEqual(self.form().call("sys.f",{}),3)
 def test_cycle(self):
  self.mods["Base"]["extends"]=["C"]
  with self.assertRaisesRegex(ModelError,"cycle"):self.form()
 def test_missing_parent(self):
  self.mods["C"]["extends"].append("Missing")
  with self.assertRaisesRegex(ModelError,"unknown module"):self.form()
 def test_duplicate_parent(self):
  self.mods["C"]["extends"].append("A")
  with self.assertRaisesRegex(ModelError,"parent list"):self.form()
 def test_parent_cannot_reference_child(self):
  self.mods["A"]["components"]["sys1"]["functions"]["bad"]=fn({},"Int",ret(call("sys4.run",x=lit(1),y=lit(2),z=lit(3))))
  with self.assertRaisesRegex(ModelError,"unknown functions"):self.form()
 def test_state_and_contract(self):
  before={"value":4};after=self.form().call("sys4.advance",dict(counter=before,delta=3))
  self.assertEqual(after,{"value":7});self.assertEqual(before,{"value":4})
  with self.assertRaisesRegex(ModelError,"precondition"):self.form().call("sys4.advance",dict(counter=before,delta=-1))
 def test_finite_contract_audit(self):
  result=audit(self.form("Base"),self.form("C"),"sys2.fun_add",{"x":[-2,0,2],"y":[-1,0,3]})
  self.assertEqual((result["status"],result["accepted"]),("PASS_FINITE",9))
 def test_dynamic_contract_regression_detected(self):
  self.mods={"A":mod(functions={"ok":fn({},"Bool",ret(lit(True))),
       "f":constant(1,requires=[call("sys.ok")])}),
   "C":mod(["A"],functions={"ok":fn({},"Bool",ret(lit(False)),redefines=["A"])})}
  result=audit(self.form("A"),self.form("C"),"sys.f",{})
  self.assertEqual(result["status"],"PASS_FINITE")
  self.mods["C"]["components"]["sys"]["functions"]["f"]=constant(1,requires=[call("sys.ok")],redefines=["A"])
  result=audit(self.form("A"),self.form("C"),"sys.f",{})
  self.assertEqual(result["status"],"FAIL")
  self.assertIn("precondition",result["violations"][0]["reason"])
 def test_audit_budget_is_unknown(self):
  result=audit(self.form("Base"),self.form("C"),"sys2.fun_add",{"x":[1],"y":[2]},budget=0)
  self.assertEqual(result["status"],"UNKNOWN")
 def test_audit_no_accepted_cases_is_unknown(self):
  self.mods={"A":mod(functions={"f":constant(1,requires=[lit(False)])}),"C":mod(["A"])}
  self.assertEqual(audit(self.form("A"),self.form("C"),"sys.f",{})["status"],"UNKNOWN")
 def test_postcondition(self):
  self.mods={"C":mod(functions={"f":constant(2,ensures=[op("lt",var("result"),lit(0))])})}
  with self.assertRaisesRegex(ModelError,"postcondition"):self.form().call("sys.f",{})
 def test_recursive_budget(self):
  self.mods={"C":mod(functions={"f":fn({},"Int",ret(call("sys.f")))})}
  with self.assertRaisesRegex(ModelError,"budget"):self.form().call("sys.f",{},budget=10)
 def test_branch_scope(self):
  self.mods={"C":mod(functions={"f":fn({},"Int",
   {"if":[lit(True),[{"let":["x",lit(1)]}],[{"let":["x",lit(2)]}]]},ret(var("x")))})}
  with self.assertRaisesRegex(ModelError,"unknown variable"):self.form()
 def test_wrong_call_type(self):
  self.mods["C"]["components"]["sys4"]["functions"]["bad"]=fn({},"Int",ret(call("sys2.fun_add",x=lit(True),y=lit(2))))
  with self.assertRaisesRegex(ModelError,"call type"):self.form()
 def test_input_bool_is_not_int(self):
  with self.assertRaisesRegex(ModelError,"input type"):self.form().call("sys2.fun_add",dict(x=True,y=1))

class SelfTests(unittest.TestCase):
 def setUp(self):
  self.model=read("self");self.system=System(self.model["modules"],"L1")
 def check(self,x):return self.system.call("Meta.check",{"model":x})
 def test_self_structure_and_execution(self):
  self.assertTrue(self.system.valid(self.model,"Meta.System"));self.assertTrue(self.check(self.model))
 def test_multi_source_model(self):self.assertTrue(self.check(read("example")))
 def test_cycle(self):
  x=read("example");x["modules"]["Base"]["extends"]=["C"];self.assertFalse(self.check(x))
 def test_missing_parent(self):
  x=read("example");x["modules"]["C"]["extends"].append("Missing");self.assertFalse(self.check(x))
 def test_duplicate_parent(self):
  x=read("example");x["modules"]["C"]["extends"].append("A");self.assertFalse(self.check(x))
 def test_duplicate_enum(self):
  x=read("example");x["modules"]["Base"]["components"]["sys2"]["types"]["TaskType"]["values"]=["X","X"]
  self.assertFalse(self.check(x))
 def test_kind_mismatch(self):
  x=read("example");x["modules"]["Base"]["components"]["sys2"]["types"]["TaskType"]["kind"]="record"
  self.assertFalse(self.check(x))
 def test_bad_ast(self):
  x=read("example");x["modules"]["Base"]["components"]["sys2"]["functions"]["fun_add"]["body"]=[{"bad":1}]
  with self.assertRaisesRegex(ModelError,"input type"):self.check(x)
 def test_self_check_is_not_complete_compiler(self):
  x=read("example");x["modules"]["C"]["components"]["sys4"]["functions"]["run"]["result"]="Missing.Type"
  self.assertTrue(self.check(x))
  with self.assertRaisesRegex(ModelError,"unknown types"):System(x["modules"],"C")

if __name__=="__main__":unittest.main(verbosity=2)
