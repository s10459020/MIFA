"""Executable candidate model. The JSON model defines the metamodel's data shapes."""
from copy import deepcopy
import re

class ModelError(ValueError):
    pass

PRIMITIVES = {"Text": str, "Bool": bool, "Number": (int, float)}
SPECIAL = {"Any", "TypeRef", "BehaviorRef", "ConstraintRef", "RelationRef"}
OPS = {
    "eq": (2, lambda a,b: type(a) is type(b) and a == b),
    "gte": (2, lambda a,b: a >= b),
    "and": (None, lambda *a: all(a)),
    "or": (None, lambda *a: any(a)),
    "not": (1, lambda a: not a),
    "size": (1, lambda a: len(a)),
    "add": (2, lambda a,b: a+b),
}

class Engine:
    def __init__(self, meta, modules=()):
        self.meta = meta
        self.root = meta["name"]
        self.modules = {meta["name"]: meta}
        for m in modules:
            if m["name"] in self.modules:
                raise ModelError("duplicate module")
            self.modules[m["name"]] = m
        self.dependencies = set()
        for name, m in self.modules.items():
            self.check_value("Module", m, name, self.root)
        for name, m in self.modules.items():
            if name != self.root and m["operators"]:
                raise ModelError("only bootstrap operators are supported")
            for t in m["types"].values():
                if t["visibility"] == "public":
                    for prop in t["properties"].values():
                        if prop["visibility"] == "public":
                            self.check_exposed_type(prop["type"], name)
            for relation in m["relations"].values():
                for side in ("source", "target"):
                    lo, hi = relation[side+"_min"], relation.get(side+"_max")
                    if type(lo) is not int or lo < 0 or (hi is not None and (type(hi) is not int or hi < lo)):
                        raise ModelError("invalid multiplicity")
                    if relation["visibility"] == "public":
                        self.check_exposed_type(relation[side], name)
            for constraint in m["constraints"].values():
                self.check_expression(constraint["predicate"], name)
            for b in m["behaviors"].values():
                if b["visibility"] == "public":
                    for prop in b["inputs"].values():
                        self.check_exposed_type(prop["type"], name)
                    if "result" in b:
                        self.check_exposed_type(b["result"], name)
                self.check_flow(b, name)
        for start in self.modules:
            def visit(node, path):
                if node in path:
                    raise ModelError("module dependency cycle")
                for a, b in self.dependencies:
                    if a == node:
                        visit(b, path | {node})
            visit(start, set())
        if set(self.meta["operators"]) - set(OPS):
            raise ModelError("operator lacks bootstrap implementation")

    def check_exposed_type(self, t, owner):
        match = re.fullmatch(r"(List|Map)<(.+)>", t)
        if match:
            self.check_exposed_type(match[2], owner)
        elif t not in PRIMITIVES and t not in SPECIAL:
            _, _, definition = self.resolve(t, "types", owner, False)
            if definition["visibility"] != "public":
                raise ModelError("public interface exposes private type " + t)

    def resolve(self, ref, group, owner, record=True):
        if not isinstance(ref, str):
            raise ModelError("reference must be text")
        module, key = ref.split("::", 1) if "::" in ref else (owner, ref)
        try:
            item = self.modules[module][group][key]
        except KeyError as e:
            raise ModelError("unknown reference " + ref) from e
        if module != owner:
            if item["visibility"] != "public":
                raise ModelError("private reference " + ref)
            if record:
                self.dependencies.add((owner, module))
        return module, key, item

    def type_ref(self, t, owner):
        m = re.fullmatch(r"(List|Map)<(.+)>", t)
        if m:
            self.type_ref(m[2], owner)
        elif t not in PRIMITIVES and t not in SPECIAL:
            self.resolve(t, "types", owner)

    def check_value(self, t, value, owner, type_owner):
        m = re.fullmatch(r"(List|Map)<(.+)>", t)
        if m:
            expected = list if m[1] == "List" else dict
            if not isinstance(value, expected):
                raise ModelError("expected " + t)
            for v in (value if expected is list else value.values()):
                self.check_value(m[2], v, owner, type_owner)
        elif t == "Any":
            return
        elif t in PRIMITIVES:
            if not isinstance(value, PRIMITIVES[t]) or (t == "Number" and isinstance(value, bool)):
                raise ModelError("expected " + t)
        elif t == "TypeRef":
            self.type_ref(value, owner)
        elif t in ("BehaviorRef", "ConstraintRef", "RelationRef"):
            group = {"BehaviorRef":"behaviors","ConstraintRef":"constraints","RelationRef":"relations"}[t]
            self.resolve(value, group, owner)
        else:
            mod, _, definition = self.resolve(t, "types", type_owner, False)
            if not isinstance(value, dict):
                raise ModelError("expected object " + t)
            props = definition["properties"]
            if set(value) - set(props):
                raise ModelError("unknown properties " + str(set(value)-set(props)))
            for key, prop in props.items():
                if key not in value:
                    if not prop.get("optional"):
                        raise ModelError("missing property " + key)
                    continue
                self.check_value(prop["type"], value[key], owner, mod)
                if "enum" in prop and value[key] not in prop["enum"]:
                    raise ModelError("invalid enum " + key)

    def check_expression(self, e, owner):
        kind = e.get("kind")
        shapes = {
            "literal": ({"kind", "value"}, set()),
            "ref": ({"kind", "name"}, set()),
            "get": ({"kind", "name", "args"}, set()),
            "call": ({"kind", "name", "args"}, set()),
            "list": ({"kind", "args"}, set()),
            "related": ({"kind", "name", "args"}, set()),
            "incoming": ({"kind", "name", "args"}, set()),
            "all": ({"kind", "name", "args", "predicate"}, set()),
        }
        if kind not in shapes:
            raise ModelError("unknown expression kind")
        required, optional = shapes[kind]
        if required-set(e) or set(e)-required-optional:
            raise ModelError("invalid expression fields")
        if kind in ("get", "related", "incoming", "all") and len(e["args"]) != 1:
            raise ModelError("expression requires one receiver")
        if kind in ("related", "incoming"):
            self.resolve(e["name"], "relations", owner)
        if kind == "all":
            self.check_expression(e["predicate"], owner)
        if kind == "call":
            op = self.meta["operators"].get(e["name"])
            if not op or (not op.get("variadic") and len(e["args"]) != len(op["parameters"])):
                raise ModelError("invalid operator or arity")
        for arg in e.get("args", []):
            self.check_expression(arg, owner)

    def check_flow(self, b, owner):
        nodes = b["nodes"]
        if b["entry"] not in nodes:
            raise ModelError("missing entry")
        shapes = {
            "set": ({"target","value","next"}, set()),
            "create": ({"type","fields","bind","id","next"}, set()),
            "call": ({"behavior","args","next"}, {"bind"}),
            "decision": ({"value","yes","no"}, set()),
            "return": (set(), {"value"}),
            "link": ({"relation","source","target","next"}, set()),
            "unlink": ({"relation","source","target","next"}, set()),
        }
        for n in nodes.values():
            for key in ("value", "target", "source", "id"):
                if key in n:
                    self.check_expression(n[key], owner)
            for key in ("fields", "args"):
                if key in n:
                    for expression in n[key].values():
                        self.check_expression(expression, owner)
            required, optional = shapes[n["kind"]]
            if set(n)-{"kind"}-required-optional or required-set(n):
                raise ModelError("invalid node fields")
            for k in ("next","yes","no"):
                if k in n and n[k] not in nodes:
                    raise ModelError("unknown node " + n[k])
            if n["kind"] == "call":
                self.resolve(n["behavior"], "behaviors", owner)

    def evaluate(self, expr, env, state, owner):
        kind = expr["kind"]
        if kind == "literal" and set(expr) == {"kind","value"}:
            return deepcopy(expr["value"])
        if kind == "ref" and set(expr) == {"kind","name"}:
            if expr["name"] not in env:
                raise ModelError("unbound " + expr["name"])
            return deepcopy(env[expr["name"]])
        args = expr.get("args", [])
        if kind == "list" and set(expr) <= {"kind","args"}:
            return [self.evaluate(e, env, state, owner) for e in args]
        if kind == "get" and len(args) == 1 and "name" in expr and set(expr) <= {"kind","name","args"}:
            ref = self.evaluate(args[0], env, state, owner)
            obj, prop = self.property(ref, expr["name"], state, owner)
            return deepcopy(obj["fields"].get(expr["name"]))
        if kind in ("related", "incoming") and len(args) == 1:
            ref = self.evaluate(args[0], env, state, owner)
            mod, key, rel = self.resolve(expr["name"], "relations", owner)
            forward = kind == "related"
            self.check_runtime(rel["source" if forward else "target"], ref, mod, state)
            pairs = state.get("@links", {}).get(mod+"::"+key, [])
            return [{"$ref":p[1 if forward else 0]} for p in pairs if p[0 if forward else 1] == ref["$ref"]]
        if kind == "all" and len(args) == 1:
            items = self.evaluate(args[0], env, state, owner)
            if not isinstance(items, list):
                raise ModelError("all requires a list")
            for item in items:
                value = self.evaluate(expr["predicate"], {**env, expr["name"]:item}, state, owner)
                if type(value) is not bool: raise ModelError("expected boolean")
                if not value: return False
            return True
        if kind == "call" and "name" in expr and set(expr) <= {"kind","name","args"}:
            name = expr["name"]
            if name not in OPS:
                raise ModelError("unknown expression " + name)
            if name not in self.meta["operators"]:
                raise ModelError("undeclared operator")
            signature = self.meta["operators"][name]
            params = signature["parameters"]
            variadic = signature.get("variadic", False)
            if (variadic and len(params) != 1) or (not variadic and len(args) != len(params)):
                raise ModelError("expression arity")
            count, fn = OPS[name]
            values = [self.evaluate(e, env, state, owner) for e in args]
            for t, v in zip(params * len(values) if variadic else params, values):
                self.check_runtime(t, v, self.root, state)
            if name in ("and","or","not") and not all(type(v) is bool for v in values):
                raise ModelError("expected boolean")
            if name in ("gte","add") and not all(type(v) in (int,float) for v in values):
                raise ModelError("expected number")
            try:
                return fn(*values)
            except (ValueError, TypeError) as e:
                raise ModelError("expression failed") from e
        raise ModelError("invalid expression")

    def property(self, ref, name, state, owner):
        if not isinstance(ref, dict) or set(ref) != {"$ref"} or ref["$ref"] not in state:
            raise ModelError("invalid instance reference")
        obj = state[ref["$ref"]]
        mod, _, typ = self.resolve(obj["type"], "types", owner, False)
        if name not in typ["properties"]:
            raise ModelError("unknown property " + name)
        prop = typ["properties"][name]
        if mod != owner and prop["visibility"] != "public":
            raise ModelError("private property " + name)
        return obj, prop

    def execute(self, behavior, inputs, state, caller, limit=1000):
        """Atomic in-memory transaction. Caller owns persistence and concurrency."""
        self.check_state(state)
        staged = deepcopy(state)
        result = self._run(behavior, inputs, staged, caller, [limit])
        self.check_state(staged)
        return result, staged

    def _run(self, ref, inputs, state, caller, budget):
        owner, _, b = self.resolve(ref, "behaviors", caller)
        self.check_value("Map<Property>", b["inputs"], owner, self.root)
        self.check_fields(b["inputs"], inputs, owner, state)
        env = deepcopy(inputs)
        for c in b.get("requires", []):
            self.check_predicate(c, env, state, owner)
        node = b["entry"]
        while True:
            budget[0] -= 1
            if budget[0] < 0:
                raise ModelError("execution limit")
            n = b["nodes"][node]
            ev = lambda e: self.evaluate(e, env, state, owner)
            kind = n["kind"]
            if kind == "decision":
                condition = ev(n["value"])
                if type(condition) is not bool:
                    raise ModelError("expected boolean decision")
                node = n["yes"] if condition else n["no"]
                continue
            if kind == "return":
                result = ev(n["value"]) if "value" in n else None
                if "result" in b:
                    self.check_runtime(b["result"], result, owner, state)
                elif result is not None:
                    raise ModelError("unexpected result")
                for c in b.get("ensures", []):
                    self.check_predicate(c, {**env, "result":result}, state, owner)
                return result
            if kind == "create":
                mod, key, typ = self.resolve(n["type"], "types", owner)
                if mod != owner:
                    raise ModelError("cannot create foreign type")
                ident = ev(n["id"])
                binding = n["bind"]
                if not isinstance(ident, str) or not ident or ident in state or binding in env:
                    raise ModelError("invalid or duplicate identity or binding")
                fields = {k:ev(v) for k,v in n["fields"].items()}
                self.check_fields(typ["properties"], fields, mod, state)
                state[ident] = {"type":mod+"::"+key,"fields":fields}
                env[binding] = {"$ref":ident}
            elif kind == "set":
                target = n["target"]
                if target.get("kind") != "get" or len(target.get("args", [])) != 1:
                    raise ModelError("set requires property target")
                instance = ev(target["args"][0])
                obj, prop = self.property(instance, target["name"], state, owner)
                mod, _, _ = self.resolve(obj["type"], "types", owner, False)
                if mod != owner:
                    raise ModelError("cannot mutate foreign type")
                value = ev(n["value"])
                self.check_runtime(prop["type"], value, mod, state)
                obj["fields"][target["name"]] = value
            elif kind in ("link", "unlink"):
                mod, key, relation = self.resolve(n["relation"], "relations", owner)
                if mod != owner:
                    raise ModelError("cannot mutate foreign relation")
                src, dst = ev(n["source"]), ev(n["target"])
                self.check_runtime(relation["source"], src, mod, state)
                self.check_runtime(relation["target"], dst, mod, state)
                pairs = state.setdefault("@links", {}).setdefault(mod+"::"+key, [])
                pair = [src["$ref"], dst["$ref"]]
                if kind == "link":
                    if pair in pairs: raise ModelError("duplicate link")
                    pairs.append(pair)
                else:
                    if pair not in pairs: raise ModelError("missing link")
                    pairs.remove(pair)
            elif kind == "call":
                args = {k:ev(v) for k,v in n["args"].items()}
                result = self._run(n["behavior"], args, state, owner, budget)
                if "bind" in n:
                    if n["bind"] in env:
                        raise ModelError("duplicate binding")
                    env[n["bind"]] = result
            node = n["next"]

    def check_runtime(self, t, value, owner, state):
        if t in PRIMITIVES or t in SPECIAL:
            self.check_value(t, value, owner, self.root)
            return
        m = re.fullmatch(r"(List|Map)<(.+)>", t)
        if m:
            cls = list if m[1] == "List" else dict
            if not isinstance(value, cls):
                raise ModelError("expected " + t)
            for v in (value if cls is list else value.values()):
                self.check_runtime(m[2], v, owner, state)
            return
        mod, key, _ = self.resolve(t, "types", owner, False)
        if not isinstance(value, dict) or set(value) != {"$ref"} or value["$ref"] not in state:
            raise ModelError("expected instance reference " + t)
        if state[value["$ref"]]["type"] != mod+"::"+key:
            raise ModelError("instance type mismatch")

    def check_fields(self, props, fields, owner, state):
        if not isinstance(fields, dict) or set(fields)-set(props):
            raise ModelError("unknown fields")
        for key, prop in props.items():
            if key not in fields:
                if not prop.get("optional"):
                    raise ModelError("missing field " + key)
            else:
                self.check_runtime(prop["type"], fields[key], owner, state)
                if "enum" in prop and fields[key] not in prop["enum"]:
                    raise ModelError("invalid enum " + key)

    def check_predicate(self, ref, env, state, owner):
        mod, _, c = self.resolve(ref, "constraints", owner)
        result = self.evaluate(c["predicate"], env, state, mod)
        if result is not True:
            raise ModelError("constraint failed " + ref)

    def check_state(self, state):
        if not isinstance(state, dict):
            raise ModelError("invalid state")
        objects = {k:v for k,v in state.items() if k != "@links"}
        for ident, obj in objects.items():
            if not isinstance(ident, str) or not ident or ident.startswith("@"):
                raise ModelError("invalid instance identity")
            mod, _, typ = self.resolve(obj["type"], "types", obj["type"].split("::")[0], False)
            self.check_fields(typ["properties"], obj["fields"], mod, state)
            for c in typ.get("invariants", []):
                self.check_predicate(c, {"self":{"$ref":ident}}, state, mod)
        links = state.get("@links", {})
        for ref, pairs in links.items():
            if "::" not in ref or not isinstance(pairs, list):
                raise ModelError("invalid relation state")
            self.resolve(ref, "relations", ref.split("::")[0], False)
            if any(not isinstance(p, list) or len(p) != 2 or any(x not in objects for x in p) for p in pairs):
                raise ModelError("invalid relation endpoints")
            if len({tuple(p) for p in pairs}) != len(pairs):
                raise ModelError("duplicate link")
        for mod, module in self.modules.items():
            for key, r in module["relations"].items():
                pairs = links.get(mod+"::"+key, [])
                for a, b in pairs:
                    self.check_runtime(r["source"], {"$ref":a}, mod, state)
                    self.check_runtime(r["target"], {"$ref":b}, mod, state)
                for side, index, other in (("source",0,1),("target",1,0)):
                    typ = r["target" if side == "source" else "source"]
                    tmod, tkey, _ = self.resolve(typ, "types", mod, False)
                    for ident, obj in objects.items():
                        if obj["type"] != tmod+"::"+tkey: continue
                        count = sum(p[other] == ident for p in pairs)
                        if count < r[side+"_min"] or count > r.get(side+"_max", float("inf")):
                            raise ModelError("multiplicity failed " + mod+"::"+key)
