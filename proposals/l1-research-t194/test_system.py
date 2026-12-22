import json
import unittest
from copy import deepcopy
from pathlib import Path
from system import System, ModelError

D = Path(__file__).parent
def read(n): return json.loads((D/(n+".json")).read_text())
def fn(inputs, result, *body): return dict(inputs=inputs,result=result,requires=[],ensures=[],body=list(body))
def lit(v): return {"literal":v}
def var(v): return {"var":v}
def call(p, **kw): return {"call":[p,kw]}
def ret(v): return {"return":v}

class SystemTests(unittest.TestCase):
 def setUp(self): self.modules=read("example")["modules"]
 def formed(self, selected="B"): return System(self.modules,selected)
 def test_parent_independent(self):
  a=self.formed("A")
  self.assertEqual(a.lineage,["A"])
  self.assertEqual(a.call("sys2.fun_add",dict(x=2,y=3)),5)
  with self.assertRaises(ModelError): a.call("sys1.fun_foo",dict(x=1))
 def test_inherited_function(self):
  self.assertEqual(self.formed().call("sys2.fun_add",dict(x=2,y=3)),5)
 def test_composed_flow(self):
  self.assertEqual(self.formed().call("sys1.B_in",dict(x=1,y=2,z=3)),11)
 def test_origin(self):
  s=self.formed()
  self.assertEqual(s.origins["functions","sys2.fun_add"],"A")
  self.assertEqual(s.origins["functions","sys2.fun_add2"],"B")
 def test_enum_extension(self):
  self.assertEqual(self.formed().call("sys2.echo_type",dict(value="REVIEW")),"REVIEW")
 def test_parent_enum_unchanged(self):
  with self.assertRaises(ModelError): self.formed("A").call("sys2.echo_type",dict(value="REVIEW"))
 def test_inherited_predicate(self):
  self.assertFalse(self.formed().call("sys2.is_research",dict(value="REVIEW")))
 def test_parent_not_mutated(self):
  original=deepcopy(self.modules)
  self.formed()
  self.assertEqual(original,self.modules)
 def test_cycle(self):
  self.modules["A"]["extends"]="B"
  with self.assertRaisesRegex(ModelError,"cycle"): self.formed()
 def test_missing_parent(self):
  self.modules["B"]["extends"]="C"
  with self.assertRaisesRegex(ModelError,"unknown module"): self.formed()
 def test_duplicate_function(self):
  self.modules["B"]["components"]["sys2"]["functions"]["fun_add"]=deepcopy(self.modules["A"]["components"]["sys2"]["functions"]["fun_add"])
  with self.assertRaisesRegex(ModelError,"duplicate"): self.formed()
 def test_closed_enum(self):
  self.modules["A"]["components"]["sys2"]["types"]["TaskType"]["open"]=False
  with self.assertRaisesRegex(ModelError,"duplicate"): self.formed()
 def test_duplicate_enum_value(self):
  self.modules["B"]["components"]["sys2"]["types"]["TaskType"]["values"]=["RESEARCH"]
  with self.assertRaisesRegex(ModelError,"duplicate"): self.formed()
 def test_extension_without_base(self):
  self.modules["B"]["components"]["sys2"]["types"]["Missing"]={"kind":"enum_extension","values":["X"]}
  with self.assertRaisesRegex(ModelError,"missing enum"): self.formed()
 def test_parent_cannot_reference_child(self):
  self.modules["A"]["components"]["sys2"]["functions"]["bad"]=fn({},"Int",ret(call("sys1.fun_foo",x=lit(1))))
  with self.assertRaisesRegex(ModelError,"unknown functions"): self.formed()
 def test_missing_call_argument(self):
  self.modules["B"]["components"]["sys1"]["functions"]["bad"]=fn({},"Int",ret(call("sys2.fun_add",x=lit(1))))
  with self.assertRaisesRegex(ModelError,"call arguments"): self.formed()
 def test_wrong_argument_type(self):
  self.modules["B"]["components"]["sys1"]["functions"]["bad"]=fn({},"Int",ret(call("sys2.fun_add",x=lit("x"),y=lit(1))))
  with self.assertRaisesRegex(ModelError,"call type"): self.formed()
 def test_wrong_return(self):
  self.modules["B"]["components"]["sys1"]["functions"]["bad"]=fn({},"Int",ret(lit(False)))
  with self.assertRaisesRegex(ModelError,"return type"): self.formed()
 def test_fallthrough(self):
  self.modules["B"]["components"]["sys1"]["functions"]["bad"]=fn({},"Int",{"let":["x",lit(1)]})
  with self.assertRaisesRegex(ModelError,"fall through"): self.formed()
 def test_branch(self):
  self.modules["B"]["components"]["sys1"]["functions"]["choose"]=fn({"x":"Int"},"Int",
   {"if":[{"op":["lt",[var("x"),lit(0)]]},[ret(lit(-1))],[ret(lit(1))]]})
  s=self.formed()
  self.assertEqual(s.call("sys1.choose",dict(x=-2)),-1)
  self.assertEqual(s.call("sys1.choose",dict(x=3)),1)
 def test_branch_local_scope(self):
  self.modules["B"]["components"]["sys1"]["functions"]["bad"]=fn({},"Int",
   {"if":[lit(True),[{"let":["x",lit(1)]}],[{"let":["x",lit(2)]}]]},ret(var("x")))
  with self.assertRaisesRegex(ModelError,"unknown variable"): self.formed()
 def test_budget(self):
  self.modules["B"]["components"]["sys1"]["functions"]["loop"]=fn({},"Int",ret(call("sys1.loop")))
  with self.assertRaisesRegex(ModelError,"budget"): self.formed().call("sys1.loop",{},budget=10)
 def test_explicit_state_transition(self):
  before={"value":4}
  after=self.formed().call("sys1.advance",dict(counter=before,delta=3))
  self.assertEqual(after,{"value":7})
  self.assertEqual(before,{"value":4})
 def test_inherited_contract(self):
  with self.assertRaisesRegex(ModelError,"precondition"):
   self.formed().call("sys1.advance",dict(counter={"value":4},delta=-1))
 def test_precondition(self):
  f=self.modules["A"]["components"]["sys2"]["functions"]["fun_add"]
  f["requires"]=[{"op":["lt",[lit(0),var("x")]]}]
  with self.assertRaisesRegex(ModelError,"precondition"): self.formed().call("sys2.fun_add",dict(x=0,y=2))
 def test_postcondition(self):
  f=self.modules["A"]["components"]["sys2"]["functions"]["fun_add"]
  f["ensures"]=[{"op":["lt",[var("result"),lit(0)]]}]
  with self.assertRaisesRegex(ModelError,"postcondition"): self.formed().call("sys2.fun_add",dict(x=1,y=2))
 def test_contract_type(self):
  self.modules["A"]["components"]["sys2"]["functions"]["fun_add"]["requires"]=[lit(1)]
  with self.assertRaisesRegex(ModelError,"contract type"): self.formed()
 def test_bool_not_int(self):
  with self.assertRaisesRegex(ModelError,"input type"): self.formed().call("sys2.fun_add",dict(x=True,y=1))
 def test_input_fields(self):
  with self.assertRaisesRegex(ModelError,"input fields"): self.formed().call("sys2.fun_add",dict(x=1,y=2,z=3))

class MetaTests(unittest.TestCase):
 def setUp(self):
  self.model=read("self")
  self.system=System(self.model["modules"],"L1")
 def test_self_structure(self): self.assertTrue(self.system.valid(self.model,"Meta.System"))
 def test_self_execution(self): self.assertTrue(self.system.call("Meta.check",dict(model=self.model)))
 def test_example_checked(self): self.assertTrue(self.system.call("Meta.check",dict(model=read("example"))))
 def test_cycle_rejected(self):
  x=read("example");x["modules"]["A"]["extends"]="B"
  self.assertFalse(self.system.call("Meta.check",dict(model=x)))
 def test_missing_parent_rejected(self):
  x=read("example");x["modules"]["B"]["extends"]="Missing"
  self.assertFalse(self.system.call("Meta.check",dict(model=x)))
 def test_duplicate_enum_rejected(self):
  x=read("example");x["modules"]["A"]["components"]["sys2"]["types"]["TaskType"]["values"]=["X","X"]
  self.assertFalse(self.system.call("Meta.check",dict(model=x)))
 def test_mismatched_kind_rejected(self):
  x=read("example");x["modules"]["A"]["components"]["sys2"]["types"]["TaskType"]["kind"]="record"
  self.assertFalse(self.system.call("Meta.check",dict(model=x)))
 def test_bad_ast_rejected(self):
  x=read("example");x["modules"]["A"]["components"]["sys2"]["functions"]["fun_add"]["body"]=[{"nonsense":1}]
  with self.assertRaisesRegex(ModelError,"input type"): self.system.call("Meta.check",dict(model=x))
 def test_count(self): self.assertEqual(self.system.call("Meta.component_count",dict(module=self.model["modules"]["L1"])),1)

if __name__=="__main__": unittest.main(verbosity=2)
