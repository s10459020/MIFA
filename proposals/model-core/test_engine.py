import json
import unittest
from pathlib import Path
from copy import deepcopy
from engine import Engine, ModelError

META = json.loads(Path(__file__).with_name("model.json").read_text())
def prop(t, visibility="public", **kw):
    return {"type":t, "visibility":visibility, **kw}
def lit(v): return {"kind":"literal","value":v}
def ref(n): return {"kind":"ref","name":n}
def get(n, key): return {"kind":"get","name":key,"args":[ref(n)]}
def call(n,*args): return {"kind":"call","name":n,"args":list(args)}
def module(name,types=None,behaviors=None,constraints=None):
    return {"name":name,"types":types or {},"behaviors":behaviors or {},
            "constraints":constraints or {},"operators":{},"relations":{}}

def bank():
    return module("Bank",
      {"Counter":{"visibility":"public","properties":{"count":prop("Number"),"secret":prop("Text","private")},"invariants":["Nonnegative"]},
       "Hidden":{"visibility":"private","properties":{}}},
      {"increment":{"visibility":"public","inputs":{"c":prop("Counter")},"result":"Number","entry":"update",
        "nodes":{"update":{"kind":"set","target":get("c","count"),"value":call("add",get("c","count"),lit(1)),"next":"done"},
                 "done":{"kind":"return","value":get("c","count")}}},
       "breakInvariant":{"visibility":"public","inputs":{"c":prop("Counter")},"entry":"update",
        "nodes":{"update":{"kind":"set","target":get("c","count"),"value":lit(-1),"next":"done"},
                 "done":{"kind":"return"}}}},
      {"Nonnegative":{"visibility":"private","predicate":call("gte",get("self","count"),lit(0))}})

def client():
    return module("Client", behaviors={
        "run":{"visibility":"public","inputs":{"c":prop("Bank::Counter")},"result":"Number","entry":"invoke",
               "nodes":{"invoke":{"kind":"call","behavior":"Bank::increment","args":{"c":ref("c")},"bind":"n","next":"done"},
                        "done":{"kind":"return","value":ref("n")}}}})

class ModelTests(unittest.TestCase):
    def test_self_description(self):
        Engine(META)
    def test_cross_module_execution(self):
        e=Engine(META,[bank(),client()])
        state={"c1":{"type":"Bank::Counter","fields":{"count":2,"secret":"x"}}}
        result, after=e.execute("Client::run",{"c":{"$ref":"c1"}},state,"Client")
        self.assertEqual(result,3)
        self.assertEqual(state["c1"]["fields"]["count"],2)
        self.assertEqual(after["c1"]["fields"]["count"],3)
        self.assertIn(("Client","Bank"),e.dependencies)
    def test_rollback(self):
        e=Engine(META,[bank()])
        state={"c1":{"type":"Bank::Counter","fields":{"count":2,"secret":"x"}}}
        before=deepcopy(state)
        with self.assertRaises(ModelError):
            e.execute("Bank::breakInvariant",{"c":{"$ref":"c1"}},state,"Bank")
        self.assertEqual(state,before)
    def test_private_type_and_behavior(self):
        c=client();c["types"]["Leak"]={"visibility":"public","properties":{"x":prop("Bank::Hidden")}}
        with self.assertRaises(ModelError): Engine(META,[bank(),c])
        b=bank();b["behaviors"]["increment"]["visibility"]="private"
        with self.assertRaises(ModelError): Engine(META,[b,client()])
    def test_private_property(self):
        e=Engine(META,[bank(),client()])
        with self.assertRaises(ModelError):
            e.evaluate(get("c","secret"),{"c":{"$ref":"c1"}},
                       {"c1":{"type":"Bank::Counter","fields":{"count":2,"secret":"x"}}},"Client")
    def test_views_use_model(self):
        from views import package_view, class_view, activity_view
        e=Engine(META,[bank(),client()])
        self.assertIn('..>',package_view(e))
        self.assertIn('+count : Number',class_view(e,'Bank'))
        self.assertIn(':set c.count;',activity_view(e,'Bank::increment','Client'))
    def test_create_and_decision(self):
        b=bank()
        b["behaviors"]["make"]={
            "visibility":"public","inputs":{"id":prop("Text")},"result":"Counter","entry":"create",
            "nodes":{
                "create":{"kind":"create","type":"Counter","id":ref("id"),"bind":"new",
                          "fields":{"count":lit(0),"secret":lit("x")},"next":"check"},
                "check":{"kind":"decision","value":call("gte",get("new","count"),lit(0)),
                         "yes":"done","no":"bad"},
                "done":{"kind":"return","value":ref("new")},
                "bad":{"kind":"return","value":lit("invalid")}}}
        e=Engine(META,[b])
        result,state=e.execute("Bank::make",{"id":"c1"},{},"Bank")
        self.assertEqual(result,{"$ref":"c1"})
        self.assertEqual(state["c1"]["fields"]["count"],0)
        with self.assertRaises(ModelError): e.execute("Bank::make",{"id":"c1"},state,"Bank")
    def test_relation_bounds(self):
        b=bank()
        b["relations"]={"pair":{"visibility":"public","source":"Counter","target":"Counter",
                               "source_min":0,"source_max":1,"target_min":0,"target_max":1}}
        b["behaviors"]["pairUp"]={"visibility":"public","inputs":{"a":prop("Counter"),"b":prop("Counter")},
          "entry":"link","nodes":{"link":{"kind":"link","relation":"pair","source":ref("a"),
                                         "target":ref("b"),"next":"done"},"done":{"kind":"return"}}}
        e=Engine(META,[b])
        state={k:{"type":"Bank::Counter","fields":{"count":0,"secret":"x"}} for k in ("a","b","c")}
        _,s=e.execute("Bank::pairUp",{"a":{"$ref":"a"},"b":{"$ref":"b"}},state,"Bank")
        self.assertEqual(s["@links"]["Bank::pair"],[["a","b"]])
        with self.assertRaises(ModelError):
            e.execute("Bank::pairUp",{"a":{"$ref":"a"},"b":{"$ref":"c"}},s,"Bank")
        self.assertEqual(s["@links"]["Bank::pair"],[["a","b"]])
    def test_relation_query_and_quantifier(self):
        b=bank()
        b["relations"]={"pair":{"visibility":"public","source":"Counter","target":"Counter",
                               "source_min":0,"target_min":0}}
        e=Engine(META,[b])
        state={"a":{"type":"Bank::Counter","fields":{"count":1,"secret":"x"}},
               "b":{"type":"Bank::Counter","fields":{"count":2,"secret":"y"}},
               "@links":{"Bank::pair":[["a","b"]]}}
        q={"kind":"all","name":"item","args":[{"kind":"related","name":"pair","args":[ref("a")]}],
           "predicate":call("gte",get("item","count"),lit(0))}
        e.check_expression(q,"Bank")
        self.assertTrue(e.evaluate(q,{"a":{"$ref":"a"}},state,"Bank"))
        self.assertTrue(e.evaluate(q,{"a":{"$ref":"b"}},state,"Bank"))
    def test_invalid_flow(self):
        b=bank();b["behaviors"]["increment"]["nodes"]["update"]["next"]="missing"
        with self.assertRaises(ModelError): Engine(META,[b])
    def test_invalid_expression(self):
        e=Engine(META,[bank()])
        with self.assertRaises(ModelError): e.evaluate(call("add",lit(True),lit(1)),{},{},"Bank")

if __name__ == "__main__": unittest.main()
