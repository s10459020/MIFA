from l1_source import load_projection
"""Check L1 signatures against the notation used by the current L2 modules."""
import copy
import json
import unittest
from pathlib import Path
from validate_l1 import CURRENT, BASELINE, validate_document
from signature_rules import bind_arguments


class RuleStructure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.l1 = load_projection(CURRENT)
        cls.schema = json.loads(BASELINE.read_text())
        cls.modules = [json.loads((CURRENT / p).read_text()) for p in cls.l1["modules"]]
        cls.elements = {e["id"]: e for m in cls.modules for e in m["definition"]["elements"]}
        cls.relations = {r["id"]: r for m in cls.modules for r in m["definition"]["relations"]}

    def test_signatures(self):
        types = self.l1["types"]
        vocabulary = set(types["primitives"]) | set(types["categories"])
        for group in (types["constructors"], self.l1["expressions"], self.l1["effects"]):
            for name, sig in group.items():
                with self.subTest(name=name):
                    if sig["form"] == "array":
                        self.assertEqual(set(sig["order"]), set(sig["inputs"]))
                        self.assertEqual(len(sig["order"]), len(sig["inputs"]))
                    else:
                        self.assertNotIn("order", sig)
                    self.assertLessEqual(set(sig.get("optional", [])), set(sig["inputs"]))
                    self.assertLessEqual(set(sig["inputs"].values()) | {sig["returns"]}, vocabulary)

    def test_schema_rejects_broken_contracts(self):
        mutations = [
            lambda p: p["types"]["primitives"]["ID"].update(json_type="invalid"),
            lambda p: p["expressions"]["eq"].pop("form"),
            lambda p: p["expressions"]["eq"].update(form="invalid"),
            lambda p: p["expressions"]["eq"].update(inputs=[]),
            lambda p: p["expressions"]["eq"].update(returns=42),
            lambda p: p["effects"]["link"].pop("order"),
            lambda p: p["values"]["references"].pop("scope"),
        ]
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                candidate = copy.deepcopy(self.l1)
                mutate(candidate)
                self.assertTrue(validate_document(candidate, self.schema))

    def check_ref(self, kind, value):
        if kind == "ElementRef":
            self.assertIn(value, self.elements)
        elif kind == "RelationRef":
            self.assertIn(value, self.relations)
        elif kind == "InstanceRef":
            self.assertIsInstance(value, str)
            self.assertTrue(value.startswith("$"))

    def check_expression(self, value):
        if not isinstance(value, dict):
            return
        self.assertEqual(len(value), 1)
        name, args = next(iter(value.items()))
        sig = self.l1["expressions"][name]
        if sig["form"] == "record":
            self.assertIsInstance(args, dict)
            self.assertLessEqual(set(args), set(sig["inputs"]))
            self.assertLessEqual(set(sig["inputs"]) - set(sig.get("optional", [])), set(args))
            for key, arg in args.items():
                self.check_ref(sig["inputs"][key], arg)
                if key == "where":
                    self.check_expression(arg)
        elif sig["form"] == "array":
            self.assertIsInstance(args, list)
            if name not in ("and", "or"):
                self.assertEqual(len(args), len(sig["order"]))
            for arg in args:
                self.check_expression(arg)
        else:
            key, = bind_arguments(sig, args)
            self.check_ref(sig["inputs"][key], args)

    def test_current_constraints_and_effects(self):
        for module in self.modules:
            for rule in module["constraint"]["rules"]:
                with self.subTest(rule=rule["id"]):
                    self.check_expression(rule["require"])
            for op in module["function"]["operations"]:
                for effect in op.get("effects", []):
                    with self.subTest(operation=op["id"], effect=effect):
                        self.assertEqual(len(effect), 1)
                        name, args = next(iter(effect.items()))
                        sig = self.l1["effects"][name]
                        if sig["form"] == "record":
                            self.assertIsInstance(args, dict)
                            self.assertEqual(set(args), set(sig["inputs"]))
                            for key, arg in args.items():
                                self.check_ref(sig["inputs"][key], arg)
                        elif sig["form"] == "array":
                            self.assertIsInstance(args, list)
                            self.assertEqual(len(args), len(sig["order"]))
                            for key, arg in zip(sig["order"], args):
                                self.check_ref(sig["inputs"][key], arg)
                        else:
                            key, = bind_arguments(sig, args)
            self.check_ref(sig["inputs"][key], args)

    def test_attribute_type_forms(self):
        constructors = self.l1["types"]["constructors"]
        primitives = self.l1["types"]["primitives"]
        def check(spec):
            if isinstance(spec, str):
                self.assertIn(spec, primitives)
                return
            self.assertEqual(len(spec), 1)
            name, value = next(iter(spec.items()))
            self.assertIn(name, constructors)
            if name == "enum":
                self.assertIsInstance(value, list)
                self.assertTrue(value)
                self.assertEqual(len(value), len(set(value)))
            elif name == "optional":
                check(value)
            elif name == "ref":
                self.check_ref("ElementRef", value)
        for element in self.elements.values():
            for spec in element["attrs"].values():
                check(spec)


if __name__ == "__main__":
    unittest.main()
