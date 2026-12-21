from l1_source import load_projection
"""Regression checks for compact signatures and affected example operations."""
import copy
import json
import unittest
from signature_rules import bind_arguments
from validate_l1 import CURRENT


def legacy_signature(sig):
    old = copy.deepcopy(sig)
    old.setdefault("optional", [])
    old.setdefault("order", list(old["inputs"]))
    return old


def legacy_bind(sig, value):
    if sig["form"] == "value":
        return {sig["order"][0]: value}
    if sig["form"] == "record":
        if not set(sig["inputs"]) - set(sig["optional"]) <= set(value) <= set(sig["inputs"]):
            raise ValueError()
        return dict(value)
    order = sig["order"]
    if len(order) == 1 and sig["inputs"][order[0]] == "BoolList":
        if not isinstance(value, list):
            raise ValueError()
        return {order[0]: value}
    if not isinstance(value, list) or len(value) != len(order):
        raise ValueError()
    return dict(zip(order, value))


class MinimalRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.l1 = load_projection(CURRENT)
        cls.modules = [json.loads((CURRENT / f).read_text()) for f in cls.l1["modules"]]
        cls.ops = {o["id"]: o for m in cls.modules for o in m["function"]["operations"]}
        cls.rules = [c for m in cls.modules for c in m["constraint"]["rules"]]

    def test_defaults_and_invalid_arguments(self):
        self.assertNotIn("mode_rules", self.l1)
        self.assertEqual(self.l1["types"]["primitives"]["Bool"]["json_type"], "boolean")
        sig = self.l1["expressions"]["sum"]
        base = {"relation": "R003", "from": "$input.a", "attribute": "weight"}
        self.assertEqual(bind_arguments(sig, base), base)
        with self.assertRaises(ValueError):
            bind_arguments(sig, {"relation": "R003"})
        with self.assertRaises(ValueError):
            bind_arguments(self.l1["expressions"]["eq"], [1])
        with self.assertRaises(ValueError):
            bind_arguments(self.l1["expressions"]["and"], True)

    def test_binding_matches_legacy(self):
        for group in (self.l1["types"]["constructors"], self.l1["expressions"], self.l1["effects"]):
            for name, sig in group.items():
                if sig["form"] == "record":
                    examples = [dict.fromkeys(sig["inputs"], "x"),
                                dict.fromkeys(set(sig["inputs"]) - set(sig.get("optional", [])), "x")]
                elif sig["form"] == "value":
                    examples = ["x", None]
                else:
                    examples = [["x"] * (3 if name in ("and", "or") else len(sig["order"]))]
                for value in examples:
                    with self.subTest(name=name, value=value):
                        self.assertEqual(bind_arguments(sig, value), legacy_bind(legacy_signature(sig), value))

    def run_example(self, use_legacy):
        # Small reference interpreter for the operations used in this example.
        rows, links, results = {}, set(), []
        def bind(group, name, value):
            sig = self.l1[group][name]
            return legacy_bind(legacy_signature(sig), value) if use_legacy else bind_arguments(sig, value)
        def resolve(value, env):
            if not isinstance(value, str) or not value.startswith("$"):
                return value
            parts = value[1:].split(".")
            out = env[parts[0]]
            for part in parts[1:]:
                out = rows[out][part] if isinstance(out, tuple) else out[part]
            return out
        def evaluate(expr, env):
            if not isinstance(expr, dict):
                return resolve(expr, env)
            name, value = next(iter(expr.items()))
            args = bind("expressions", name, value)
            if name == "size":
                return sum(k[0] == args["element"] for k in rows)
            if name == "eq":
                return evaluate(args["left"], env) == evaluate(args["right"], env)
            if name == "nonblank":
                return bool(evaluate(args["value"], env).strip())
            if name == "all":
                source = resolve(args["from"], env)
                targets = [b for r, a, b in links if r == args["relation"] and a == source]
                return all(evaluate(args["where"], dict(env, item=t)) for t in targets)
            raise ValueError(name)
        def call(fid, inputs):
            env = dict(inputs, input=inputs)
            if not all(evaluate(c["require"], env) for c in self.rules if c.get("operation") == fid):
                results.append(False)
                return
            for effect in self.ops[fid].get("effects", []):
                name, value = next(iter(effect.items()))
                args = bind("effects", name, value)
                if name == "create":
                    attrs = {k: resolve(v, env) for k, v in args["attrs"].items()}
                    key = (args["type"], attrs["id"])
                    if key in rows: raise ValueError("duplicate")
                    rows[key] = attrs
                    env[args["as"]] = key
                elif name == "set":
                    path, field = args["target"].rsplit(".", 1)
                    rows[resolve(path, env)][field] = resolve(args["value"], env)
                elif name in ("link", "unlink"):
                    edge = (args["relation"], resolve(args["from"], env), resolve(args["to"], env))
                    if name == "link": links.add(edge)
                    else: links.remove(edge)
                else:
                    raise ValueError(name)
            results.append(True)
        call("F001", {"id": "p"})
        call("F001", {"id": "p2"})  # C001
        call("F002", {"p": ("D001", "p")})
        call("F002", {"p": ("D001", "p")})  # C002
        call("F025", {"id": "a", "title": "Aspect"})
        call("F026", {"a": ("D006", "a"), "id": "t", "criteria": "Check", "weight": 2})
        return results, rows, links

    def test_example_execution(self):
        old, new = self.run_example(True), self.run_example(False)
        self.assertEqual(old, new)
        self.assertEqual(new[0], [True, False, True, False, True, True])
        self.assertEqual(new[1][("D001", "p")]["state"], "CLOSED")
        self.assertIn(("R003", ("D006", "a"), ("D007", "t")), new[2])


if __name__ == "__main__":
    unittest.main()
