import json,copy,unittest
from pathlib import Path
from engine import Engine,Error
from build import module,sig,behavior,ret,lit,var,get,op
S=json.loads(Path(__file__).with_name("product.json").read_text())
class Tests(unittest.TestCase):
 def test_self(self):
  e=Engine(S)
  self.assertTrue(e.valid(S,"Model::System","Model"))
  self.assertEqual(e.execute("Model","Validation","check",{"system":S},{"Model":{}}),(True,{"Model":{}}))
 def test_self_rejects_signature(self):
  bad=copy.deepcopy(S);bad["modules"]["Model"]["behaviors"]["check"]["result"]="Text"
  # The modeled validation evaluates the supplied candidate as data.
  e=Engine(S)
  self.assertFalse(e.execute("Model","Validation","check",{"system":bad},{"Model":{}})[0])
 def system(self):
  signature=sig({"x":"Int"},"Int");interface={"operations":{"run":signature}}
  provider=module({},{"P":interface},{},{"run":behavior({"x":"Int"},"Int",{
   "start":dict(kind="set",target="n",value=op("add",get(var("self"),"n"),get(var("input"),"x")),next="end"),
   "end":ret(get(var("self"),"n"))})},{"n":"Int"})
  consumer=module({},{"C":interface},{"R":interface},{"run":behavior({"x":"Int"},"Int",{
   "start":dict(kind="call",port="R",operation="run",arguments={"x":get(var("input"),"x")},target="r",next="end"),
   "end":ret(var("r"))},locals={"r":"Int"})})
  return {"modules":{"A":consumer,"B":provider},"links":[dict(consumer="A",require="R",provider="B",provide="P")]}
 def test_composition(self):
  e=Engine(self.system());state={"A":{},"B":{"n":2}}
  result,new=e.execute("A","C","run",{"x":3},state)
  self.assertEqual(result,5);self.assertEqual(new["B"]["n"],5);self.assertEqual(state["B"]["n"],2)
 def test_modeled_composition_validation(self):
  e=Engine(S);s=self.system()
  self.assertTrue(e.execute("Model","Validation","check",{"system":s},{"Model":{}})[0])
  s["links"][0]["provider"]="Missing"
  self.assertFalse(e.execute("Model","Validation","check",{"system":s},{"Model":{}})[0])
 def test_link_rejects(self):
  s=self.system();s["links"].append(copy.deepcopy(s["links"][0]))
  with self.assertRaises(Error):Engine(s)
  s=self.system();s["modules"]["B"]["provides"]["P"]["operations"]["run"]["result"]="Text"
  with self.assertRaises(Error):Engine(s)
 def test_rollback(self):
  s=self.system();s["modules"]["A"]["behaviors"]["run"]["nodes"]["end"]=dict(kind="fail",value=lit("stop"))
  e=Engine(s);state={"A":{},"B":{"n":2}}
  with self.assertRaises(Error):e.execute("A","C","run",{"x":3},state)
  self.assertEqual(state["B"]["n"],2)
 def test_uninitialized(self):
  s=self.system();s["modules"]["A"]["behaviors"]["run"]["entry"]="end"
  with self.assertRaises(Error):Engine(s)
 def test_budget(self):
  e=Engine(self.system())
  with self.assertRaises(Error):e.execute("A","C","run",{"x":3},{"A":{},"B":{"n":2}},budget=2)
if __name__=="__main__":unittest.main(verbosity=2)
