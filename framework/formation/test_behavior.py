"""Regression tests for delegated work and bounded verification."""
from copy import deepcopy
from pathlib import Path
import json
import unittest
from system import System, ModelError
from document import read
from audit import audit
from test_system import fn, lit, var, ret, call, op, mod

D=Path(__file__).parent
def rec(**fields):return {"kind":"record","fields":fields}
def enum(*values):return {"kind":"enum","values":list(values),"open":False}
TYPES={"WorkTag":enum("done","failed","unknown"),"Attempt":rec(tag="sys.WorkTag",value="Text"),
       "ReviewTag":enum("pass","fail","unknown"),"Decision":rec(tag="sys.ReviewTag",value="Text")}
def perform(bind="draft",cap="work.draft",args=None):
    return {"perform":{"bind":bind,"capability":cap,"instruction":"提出設計",
                       "args":args or {},"result":"sys.Attempt"}}
def verify(bind="review",target=None,context=None,criteria=None):
    return {"verify":{"bind":bind,"capability":"work.review","criteria":criteria if criteria is not None else ["a","b"],
                      "target":target or lit("artifact"),"context":context or {},"result":"sys.Decision"}}
def module(body=None,parents=(),functions=None,types=None):
    return mod(parents,types if types is not None else deepcopy(TYPES),
               functions if functions is not None else {"run":fn({},"sys.Decision",*(body or [verify(),ret(var("review"))]))})
def response(r):
    return {"target":r["target"],"context":r["context"],"checks":[
        {"criterion":c,"verdict":"pass","evidence":{"reference":"source:"+c,"finding":"observed"}} for c in r["criteria"]]}
def sys1(body=None):return System({"M":module(body)},"M")

class BehaviorTests(unittest.TestCase):
 def test_work_and_verify_are_separately_granted(self):
  s=sys1([perform(),verify(target={"get":[var("draft"),"value"]}),ret(var("review"))])
  calls=[]
  def work(i,a):calls.append(i);return {"tag":"done","value":"artifact"}
  self.assertEqual(s.call("sys.run",{},handlers={"work.draft":work,"work.review":work})["tag"],"unknown")
  self.assertEqual(calls,["提出設計"])
  self.assertEqual(s.call("sys.run",{},handlers={"work.draft":work},verifiers={"work.review":response})["tag"],"pass")
 def test_denied_skips_argument_evaluation(self):
  target=op("at",var("m"),lit("missing"))
  s=System({"M":module(functions={"run":fn({"m":"Map<Text>"},"sys.Decision",
       verify(target=target),ret(var("review")))})},"M")
  self.assertEqual(s.call("sys.run",{"m":{}})["value"],"verifier_denied")
  with self.assertRaises(ModelError):s.call("sys.run",{"m":{}},verifiers={"work.review":response})
 def test_missing_or_malformed_work(self):
  s=System({"M":module([perform(),ret(var("draft"))],functions={
      "run":fn({},"sys.Attempt",perform(),ret(var("draft")))})},"M")
  self.assertEqual(s.call("sys.run",{})["tag"],"failed")
  self.assertEqual(s.call("sys.run",{},handlers={"work.draft":lambda i,a:None})["tag"],"unknown")
  def broken(i,a):raise RuntimeError()
  self.assertEqual(s.call("sys.run",{},handlers={"work.draft":broken})["tag"],"unknown")
 def test_bound_evidence_and_verdicts(self):
  s=sys1([verify(context={"goal":lit("goal")}),ret(var("review"))])
  def check(change):
   def host(r):
    x=response(r);change(x);return x
   return s.call("sys.run",{},verifiers={"work.review":host})["tag"]
  self.assertEqual(check(lambda x:None),"pass")
  self.assertEqual(check(lambda x:x["checks"][0].update(verdict="fail")),"fail")
  self.assertEqual(check(lambda x:x["checks"][0].update(verdict="unknown")),"unknown")
  for change in [
   lambda x:x.update(target="other"),lambda x:x["context"].update(goal="other"),
   lambda x:x["checks"].pop(),lambda x:x["checks"].append(deepcopy(x["checks"][0])),
   lambda x:x["checks"][0].update(criterion="other"),lambda x:x["checks"][0].update(verdict="maybe"),
   lambda x:x["checks"][0]["evidence"].update(reference="  "),
   lambda x:x["checks"][0]["evidence"].update(finding="\t"),
   lambda x:x.update(extra=True)]:
   with self.subTest(change=change):self.assertEqual(check(change),"unknown")
 def test_strict_nested_value_binding(self):
  r={"target":{"x":[1]},"context":{},"criteria":["a"]}
  v=response(r);v["target"]={"x":[True]}
  self.assertEqual(System._verify_response(r,v)["tag"],"unknown")
 def test_host_mutation_does_not_change_request(self):
  def mutate(r):
   r["context"]["goal"]="other";return response(r)
  s=sys1([verify(context={"goal":lit("goal")}),ret(var("review"))])
  self.assertEqual(s.call("sys.run",{},verifiers={"work.review":mutate})["tag"],"unknown")
 def test_verifier_failure(self):
  def broken(r):raise RuntimeError()
  self.assertEqual(sys1().call("sys.run",{},verifiers={"work.review":broken})["tag"],"unknown")
 def test_invalid_criteria_and_result(self):
  for criteria in ([],[" "],["a","a"]):
   with self.subTest(criteria=criteria),self.assertRaisesRegex(ModelError,"verification criteria"):
    sys1([verify(criteria=criteria),ret(var("review"))])
  m=module();m["components"]["sys"]["types"]["ReviewTag"]["open"]=True
  with self.assertRaisesRegex(ModelError,"effect result tags"):System({"M":m},"M")
 def test_contract_cannot_call_effectful_function(self):
  fs={"effect":fn({},"sys.Decision",verify(),ret(var("review"))),
      "flag":fn({},"Bool",ret(lit(True)),requires=[op("eq",{"get":[call("sys.effect"),"value"]},lit("x"))])}
  with self.assertRaisesRegex(ModelError,"delegated operation in contract"):
   System({"M":module(functions=fs)},"M")
 def test_direct_source_effect_ceiling(self):
  base=module(functions={"flag":fn({},"sys.Attempt",perform(),ret(var("draft"))),
                         "run":fn({},"sys.Attempt",ret(call("sys.flag")))})
  child=module(parents=["Base"],types={},functions={
      "flag":fn({},"sys.Attempt",ret({"record":["sys.Attempt",{"tag":{"enum":["sys.WorkTag","done"]},"value":lit("x")}]}),redefines=["Base"])})
  grand=module(parents=["Child"],types={},functions={
      "run":fn({},"sys.Attempt",perform(),ret(var("draft")),redefines=["Base"])})
  with self.assertRaisesRegex(ModelError,"inherited capability expansion sys.run"):
   System({"Base":base,"Child":child,"Grand":grand},"Grand")
 def test_role_switch_is_expansion(self):
  base=module(functions={"run":fn({},"sys.Decision",ret({"record":["sys.Decision",{
     "tag":{"enum":["sys.ReviewTag","unknown"]},"value":lit("x")}]}))})
  child=module(parents=["Base"],types={},functions={"run":fn({},"sys.Decision",verify(),ret(var("review")),redefines=["Base"])})
  with self.assertRaisesRegex(ModelError,"inherited capability expansion"):
   System({"Base":base,"Child":child},"Child")
 def test_contract_uses_declaration_system(self):
  base=module(functions={"flag":fn({},"Bool",ret(lit(True))),
       "run":fn({},"Bool",ret(lit(True)),requires=[call("sys.flag")])})
  child=module(parents=["Base"],types={},functions={
       "flag":fn({},"Bool",ret(lit(False)),redefines=["Base"])})
  s=System({"Base":base,"Child":child},"Child")
  self.assertTrue(s.call("sys.run",{}))
  child["components"]["sys"]["functions"]["run"]=fn({},"Bool",ret(lit(True)),
          requires=[call("sys.flag")],redefines=["Base"])
  with self.assertRaisesRegex(ModelError,"precondition"):
   System({"Base":base,"Child":child},"Child").call("sys.run",{})
 def test_audit_reports_external_unknown(self):
  base=module(functions={"run":fn({"x":"Int"},"sys.Decision",verify(),ret(var("review")))})
  child=module(parents=["Base"],types={},functions={})
  mods={"Base":base,"Child":child}
  self.assertEqual(audit(System(mods,"Base"),System(mods,"Child"),"sys.run",{"x":[1]})["status"],"UNKNOWN")
 def test_self_description_and_reader(self):
  model=read(D/"self.yaml");s=System(model["modules"],"L1")
  m={"modules":{"M":module()}}
  self.assertTrue(s.call("Meta.check",{"model":m}))
  import reader
  self.assertIn("verify review",reader.activity(sys1().lookup("functions","sys.run")))

if __name__=="__main__":unittest.main()
