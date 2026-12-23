"""Reference interpreter for the MIFA L1 research candidate."""
from copy import deepcopy
import re
import json
try:
    from .source_graph import source_order
except ImportError:
    from source_graph import source_order

class ModelError(ValueError):
    pass

def require(condition, message):
    if not condition:
        raise ModelError(message)

NAME = re.compile(r"[A-Za-z_][A-Za-z_0-9]*\Z")
PRIMITIVES = {"Text", "Int", "Bool", "Null", "Any"}

def name(value):
    require(isinstance(value, str) and NAME.fullmatch(value), "invalid name: " + str(value))
    return value

def split_path(value):
    require(isinstance(value, str) and len(value.split(".")) == 2, "expected component.member")
    a, b = value.split(".")
    return name(a), name(b)

def typ_parts(t):
    require(isinstance(t, str), "type must be text")
    if t.endswith("?"):
        return "nullable", t[:-1]
    if t.startswith("Tuple<") and t.endswith(">"):
        inner = t[6:-1]
        parts, depth, start = [], 0, 0
        for i, ch in enumerate(inner):
            if ch == "<": depth += 1
            elif ch == ">": depth -= 1
            elif ch == "," and depth == 0:
                parts.append(inner[start:i]); start = i+1
        parts.append(inner[start:])
        require(depth == 0 and all(parts), "invalid tuple type")
        return "Tuple", parts
    for prefix in ("List", "Map"):
        if t.startswith(prefix + "<") and t.endswith(">"):
            return prefix, t[len(prefix)+1:-1]
    if t in PRIMITIVES:
        return "primitive", t
    split_path(t)
    return "named", t

def unique(values):
    return len(values) == len(set(values))

def equal_values(a, b):
    if type(a) is not type(b): return False
    if isinstance(a, list):
        return len(a) == len(b) and all(equal_values(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(equal_values(a[k], b[k]) for k in a)
    return a == b

class System:
    """An effective system formed from one module and its ancestry."""
    def __init__(self, modules, selected):
        self.declarations = deepcopy(modules)
        self.selected = name(selected)
        self.components, self.origins, self.enum_origins = {}, {}, {}
        self.lineage, self._snapshots = [], {}
        try:
            source_order({k: v["extends"] for k, v in self.declarations.items()}, [selected])
        except ValueError as exc:
            raise ModelError(str(exc)) from exc
        snapshot = self._form(selected, [])
        self._install(snapshot)
        self.lineage = list(snapshot["lineage"])
        self.capabilities = snapshot["capabilities"]
        self._contract_systems = {self.selected: self}

    def _install(self, snapshot):
        self.components = {c: {"types": {}, "functions": {}} for c in sorted(snapshot["components"])}
        self.origins, self.enum_origins = {}, {}
        for category in ("types", "functions"):
            for path, entry in snapshot[category].items():
                c, _ = split_path(path)
                self.components[c][category][path] = deepcopy(entry["data"])
                self.origins[category, path] = entry["origin"]
                if category == "types" and entry["data"]["kind"] == "enum":
                    self.enum_origins[path] = dict(entry["values"])

    def _form(self, selected, visiting):
        require(selected in self.declarations, "unknown module " + selected)
        require(selected not in visiting, "inheritance cycle: " + " -> ".join(visiting + [selected]))
        if selected in self._snapshots: return self._snapshots[selected]
        m = self.declarations[selected]
        require(type(m) is dict and set(m) == {"extends", "components"}, "module shape")
        parents = m["extends"]
        require(type(parents) is list and all(type(p) is str for p in parents) and unique(parents),
                "parent list " + selected)
        inherited = [self._form(name(p), visiting + [selected]) for p in sorted(parents)]
        result = {"types": {}, "functions": {}, "components": set(), "lineage": []}
        functions = {}
        for parent in inherited:
            result["components"].update(parent["components"])
            for ancestor in parent["lineage"]:
                if ancestor not in result["lineage"]: result["lineage"].append(ancestor)
            for path, incoming in parent["types"].items():
                if path not in result["types"]:
                    result["types"][path] = deepcopy(incoming)
                    continue
                old = result["types"][path]
                require(old["origin"] == incoming["origin"], "type conflict " + path)
                if old["data"]["kind"] == "enum":
                    for value, origin in incoming["values"].items():
                        require(value not in old["values"] or old["values"][value] == origin,
                                "enum value conflict " + path + "." + value)
                        old["values"][value] = origin
                    old["data"]["values"] = sorted(old["values"])
                else:
                    require(equal_values(old["data"], incoming["data"]), "type conflict " + path)
            for path, incoming in parent["functions"].items():
                functions.setdefault(path, {})[incoming["origin"]] = deepcopy(incoming)
        # An explicitly redefining descendant dominates its own ancestors.
        for path, candidates in functions.items():
            dominated = set().union(*(e["supersedes"] for e in candidates.values()))
            for origin in dominated:
                candidates.pop(origin, None)
        require(type(m["components"]) is dict, "components shape")
        local_functions = {}
        for c, content in m["components"].items():
            name(c)
            require(type(content) is dict and set(content) == {"types", "functions"}
                    and all(type(content[k]) is dict for k in content), "component shape")
            result["components"].add(c)
            for member, declaration in content["types"].items():
                path = c + "." + name(member)
                if path in result["types"]:
                    old = result["types"][path]
                    require(old["data"]["kind"] == "enum" and old["data"]["open"]
                            and type(declaration) is dict and declaration.get("kind") == "enum_extension",
                            "duplicate type " + path)
                    require(set(declaration) == {"kind", "values"} and type(declaration["values"]) is list
                            and all(type(v) is str for v in declaration["values"])
                            and unique(declaration["values"]), "enum extension shape " + path)
                    for value in declaration["values"]:
                        require(value not in old["values"], "duplicate enum value " + path + "." + value)
                        old["values"][value] = selected
                    old["data"]["values"] = sorted(old["values"])
                else:
                    require(type(declaration) is dict and declaration.get("kind") != "enum_extension",
                            "missing enum " + path)
                    data = deepcopy(declaration)
                    entry = {"origin": selected, "data": data}
                    if data.get("kind") == "enum":
                        require(type(data.get("values")) is list and all(type(v) is str for v in data["values"])
                                and unique(data["values"]), "enum values " + path)
                        entry["values"] = dict.fromkeys(data["values"], selected)
                        data["values"] = sorted(entry["values"])
                    result["types"][path] = entry
            for member, declaration in content["functions"].items():
                local_functions[c + "." + name(member)] = declaration
        for path in sorted(set(functions) | set(local_functions)):
            candidates = functions.get(path, {})
            if path not in local_functions:
                require(len(candidates) == 1, "function conflict " + path + ": " + ",".join(sorted(candidates)))
                result["functions"][path] = next(iter(candidates.values()))
                continue
            f = local_functions[path]
            require(type(f) is dict and type(f.get("redefines")) is list
                    and all(type(v) is str for v in f["redefines"]) and unique(f["redefines"]),
                    "redefinition declaration " + path)
            require(set(f["redefines"]) == set(candidates), "explicit redefinition required " + path)
            for old in candidates.values():
                require(all(equal_values(f.get(k), old["data"].get(k))
                            for k in ("inputs", "result", "requires", "ensures")),
                        "incompatible redefinition " + path)
            supersedes = set(candidates)
            for old in candidates.values(): supersedes.update(old["supersedes"])
            result["functions"][path] = {"origin": selected, "data": deepcopy(f), "supersedes": supersedes}
        result["lineage"].append(selected)
        self._install(result)
        self._validate()
        result["capabilities"] = self._capabilities()
        for parent in inherited:
            for path, ceiling in parent["capabilities"].items():
                require(result["capabilities"][path] <= ceiling, "inherited capability expansion " + path)
        self._snapshots[selected] = result
        return result

    def lookup(self, category, path):
        c, n = split_path(path)
        require(c in self.components and path in self.components[c][category],
                "unknown " + category + " " + path)
        return self.components[c][category][path]

    def check_type(self, t):
        k, v = typ_parts(t)
        if k == "Tuple":
            for item in v: self.check_type(item)
        elif k in ("nullable", "List", "Map"):
            self.check_type(v)
        elif k == "named":
            self.lookup("types", v)

    def valid(self, value, t, depth=0):
        require(depth < 100, "value nesting limit")
        k, v = typ_parts(t)
        if k == "nullable":
            return value is None or self.valid(value, v, depth+1)
        if k == "Tuple":
            return type(value) is list and len(value) == len(v) and all(self.valid(x, t, depth+1) for x, t in zip(value, v))
        if k == "List":
            return type(value) is list and all(self.valid(x, v, depth+1) for x in value)
        if k == "Map":
            return type(value) is dict and all(type(a) is str and self.valid(b, v, depth+1)
                                               for a, b in value.items())
        if k == "primitive":
            return {"Text": type(value) is str, "Int": type(value) is int,
                    "Bool": type(value) is bool, "Null": value is None, "Any": True}[v]
        d = self.lookup("types", v)
        if d["kind"] == "union":
            return any(self.valid(value, item, depth+1) for item in d["variants"])
        if d["kind"] == "enum":
            return type(value) is str and value in d["values"]
        return (type(value) is dict and set(value) == set(d["fields"]) and
                all(self.valid(value[f], ft, depth+1) for f, ft in d["fields"].items()))

    def _validate(self):
        for c in self.components.values():
            for path, d in c["types"].items():
                require(d.get("kind") in ("record", "enum", "union"), "unknown type kind " + path)
                if d["kind"] == "record":
                    require(set(d) == {"kind", "fields"}, "record shape " + path)
                    for f, t in d["fields"].items():
                        name(f)
                        self.check_type(t)
                elif d["kind"] == "union":
                    require(set(d) == {"kind", "variants"} and type(d["variants"]) is list
                            and d["variants"] and unique(d["variants"]), "union shape " + path)
                    for t in d["variants"]:
                        require(typ_parts(t)[0] == "named" and self.lookup("types", t)["kind"] == "record",
                                "union variants must be records")
                else:
                    require(set(d) == {"kind", "values", "open"} and type(d["open"]) is bool,
                            "enum shape " + path)
                    require(type(d["values"]) is list and all(type(v) is str for v in d["values"])
                            and unique(d["values"]), "enum values " + path)
            for path, f in c["functions"].items():
                require(set(f) == {"inputs", "result", "body", "requires", "ensures", "redefines"}, "function shape " + path)
                require("result" not in f["inputs"], "reserved input name result")
                for n, t in f["inputs"].items():
                    name(n)
                    self.check_type(t)
                self.check_type(f["result"])
        for c in self.components.values():
            for path, f in c["functions"].items():
                for clause, scope in (("requires", f["inputs"]), ("ensures", {**f["inputs"], "result": f["result"]})):
                    require(type(f[clause]) is list and all(self.expr_type(x, scope) == "Bool" for x in f[clause]),
                            "contract type " + path)
                returns = self.check_block(f["body"], dict(f["inputs"]), f["result"])
                require(returns, "function can fall through " + path)
        caps = self._capabilities()
        for c in self.components.values():
            for path, f in c["functions"].items():
                for clause in f["requires"] + f["ensures"]:
                    require(not any(caps[p] for p in self._expression_calls(clause)),
                            "delegated operation in contract " + path)

    def _expression_calls(self, expression):
        k, v = next(iter(expression.items()))
        if k == "call":
            return {v[0]}.union(*(self._expression_calls(x) for x in v[1].values()))
        if k in ("get", "is", "as"): return self._expression_calls(v[0])
        if k == "all": return self._expression_calls(v[0]) | self._expression_calls(v[2])
        if k == "record": items = v[1].values()
        elif k in ("op", "list"): items = v[1]
        else: return set()
        return set().union(*(self._expression_calls(x) for x in items))

    def _capabilities(self):
        def block(statements):
            calls, caps = set(), set()
            for statement in statements:
                k, v = next(iter(statement.items()))
                if k == "let": calls.update(self._expression_calls(v[1]))
                elif k == "return": calls.update(self._expression_calls(v))
                elif k == "if":
                    calls.update(self._expression_calls(v[0]))
                    for branch in v[1:]:
                        c, e = block(branch); calls.update(c); caps.update(e)
                elif k in ("perform", "verify"):
                    caps.add((k, v["capability"]))
                    expressions = list(v["args"].values()) if k == "perform" else [
                        v["target"], *v["context"].values()]
                    for ex in expressions: calls.update(self._expression_calls(ex))
            return calls, caps
        graph, caps = {}, {}
        for component in self.components.values():
            for path, f in component["functions"].items():
                graph[path], caps[path] = block(f["body"])
        while True:
            updated = {p: caps[p].union(*(caps[q] for q in calls)) for p, calls in graph.items()}
            if updated == caps: return caps
            caps = updated

    def _effect_result_type(self, t, tags):
        d = self.lookup("types", t)
        require(d["kind"] == "record" and set(d["fields"]) == {"tag", "value"}
                and d["fields"]["value"] == "Text", "effect result shape")
        tag = self.lookup("types", d["fields"]["tag"])
        require(tag["kind"] == "enum" and not tag["open"] and set(tag["values"]) == set(tags),
                "effect result tags")

    def expr_type(self, e, scope):
        require(type(e) is dict and len(e) == 1, "expression shape")
        k, v = next(iter(e.items()))
        if k == "literal":
            if v is None: return "Null"
            if type(v) is bool: return "Bool"
            if type(v) is int: return "Int"
            if type(v) is str: return "Text"
            raise ModelError("literal must be scalar")
        if k == "var":
            require(v in scope, "unknown variable " + str(v))
            return scope[v]
        if k == "enum":
            t, item = v
            d = self.lookup("types", t)
            require(d["kind"] == "enum" and item in d["values"], "invalid enum literal " + t)
            return t
        if k == "record":
            t, fields = v
            d = self.lookup("types", t)
            require(d["kind"] == "record" and set(fields) == set(d["fields"]), "record fields " + t)
            for f, ex in fields.items():
                require(self.assignable(self.expr_type(ex, scope), d["fields"][f]), "record field type " + f)
            return t
        if k == "get":
            ex, field = v
            t = self.expr_type(ex, scope)
            d = self.lookup("types", t)
            if d["kind"] == "union":
                variants = [self.lookup("types", t) for t in d["variants"]]
                require(all(field in x["fields"] for x in variants), "unknown union field " + field)
                types = {x["fields"][field] for x in variants}
                require(len(types) == 1, "ambiguous union field " + field)
                return next(iter(types))
            require(d["kind"] == "record" and field in d["fields"], "unknown field " + field)
            return d["fields"][field]
        if k == "list":
            item, expressions = v
            self.check_type(item)
            require(type(expressions) is list and all(self.assignable(self.expr_type(x, scope), item) for x in expressions), "list elements")
            return "List<" + item + ">"
        if k in ("is", "as"):
            ex, target = v
            actual = self.expr_type(ex, scope)
            self.check_type(target)
            d = self.lookup("types", actual)
            require(d["kind"] == "union" and target in d["variants"], "invalid union projection")
            return "Bool" if k == "is" else target
        if k == "call":
            path, args = v
            f = self.lookup("functions", path)
            require(set(args) == set(f["inputs"]), "call arguments " + path)
            for n, ex in args.items():
                require(self.assignable(self.expr_type(ex, scope), f["inputs"][n]), "call type " + path)
            return f["result"]
        if k == "op":
            op, args = v
            ts = [self.expr_type(x, scope) for x in args]
            if op in ("add", "sub", "lt"):
                require(ts == ["Int", "Int"], "integer operands")
                return "Bool" if op == "lt" else "Int"
            if op == "eq":
                require(len(ts) == 2 and (self.assignable(ts[0], ts[1]) or self.assignable(ts[1], ts[0])),
                        "equality operands")
                return "Bool"
            if op in ("and", "or"):
                require(len(ts) >= 2 and all(t == "Bool" for t in ts), "boolean operands")
                return "Bool"
            if op == "not":
                require(ts == ["Bool"], "not operand")
                return "Bool"
            if op == "len":
                require(len(ts) == 1 and (ts[0] == "Text" or typ_parts(ts[0])[0] in ("List", "Map")),
                        "length operand")
                return "Int"
            if op == "unique":
                require(len(ts) == 1 and ts[0] in ("List<Text>", "List<Int>"), "unique operand")
                return "Bool"
            if op == "at":
                require(len(ts) == 2 and typ_parts(ts[0])[0] == "Map" and ts[1] == "Text", "map lookup")
                return typ_parts(ts[0])[1]
            if op == "append":
                require(len(ts) == 2 and typ_parts(ts[0])[0] == "List" and self.assignable(ts[1], typ_parts(ts[0])[1]), "list append")
                return ts[0]
            if op in ("keys", "values"):
                require(len(ts) == 1 and typ_parts(ts[0])[0] == "Map", "map operand")
                return "List<Text>" if op == "keys" else "List<" + typ_parts(ts[0])[1] + ">"
            if op == "has":
                require(len(ts) == 2 and typ_parts(ts[0])[0] == "Map" and ts[1] == "Text", "map key")
                return "Bool"
            if op == "coalesce":
                require(len(ts) == 2 and ts[0] == ts[1] + "?", "coalesce operands")
                return ts[1]
            if op == "contains":
                require(len(ts) == 2 and typ_parts(ts[0])[0] == "List" and
                        self.assignable(ts[1], typ_parts(ts[0])[1]), "contains operands")
                return "Bool"
            raise ModelError("unknown operator " + op)
        if k == "all":
            collection, variable, test = v
            t = self.expr_type(collection, scope)
            kind, item = typ_parts(t)
            require(kind == "List" and name(variable) not in scope, "quantifier scope")
            require(self.expr_type(test, {**scope, variable: item}) == "Bool", "quantifier predicate")
            return "Bool"
        raise ModelError("unknown expression " + k)

    @staticmethod
    def assignable(actual, expected):
        return actual == expected or expected == "Any" or (expected.endswith("?") and
               actual in ("Null", expected[:-1]))

    def check_block(self, body, scope, result):
        require(type(body) is list and body, "empty block")
        scope = dict(scope)
        terminated = False
        for s in body:
            require(not terminated and type(s) is dict and len(s) == 1, "unreachable or invalid statement")
            k, v = next(iter(s.items()))
            if k == "let":
                n, ex = v
                require(name(n) not in scope, "duplicate local " + n)
                scope[n] = self.expr_type(ex, scope)
            elif k in ("perform", "verify"):
                fields = ({"bind", "capability", "instruction", "args", "result"} if k == "perform"
                          else {"bind", "capability", "criteria", "target", "context", "result"})
                require(type(v) is dict and set(v) == fields, k + " shape")
                n = name(v["bind"])
                require(n not in scope, "duplicate local " + n)
                split_path(v["capability"])
                self._effect_result_type(v["result"], ("done", "failed", "unknown") if k == "perform"
                                         else ("pass", "fail", "unknown"))
                if k == "perform":
                    require(type(v["instruction"]) is str and v["instruction"].strip(), "empty instruction")
                    expressions = v["args"]
                else:
                    criteria = v["criteria"]
                    require(type(criteria) is list and criteria and all(type(c) is str and c.strip() for c in criteria)
                            and unique(criteria), "verification criteria")
                    self.expr_type(v["target"], scope)
                    expressions = v["context"]
                require(type(expressions) is dict and all(type(key) is str for key in expressions), "effect arguments")
                for ex in expressions.values(): self.expr_type(ex, scope)
                scope[n] = v["result"]
            elif k == "return":
                require(self.assignable(self.expr_type(v, scope), result), "return type")
                terminated = True
            elif k == "if":
                cond, yes, no = v
                require(self.expr_type(cond, scope) == "Bool", "condition type")
                a = self.check_block(yes, scope, result)
                b = self.check_block(no, scope, result)
                terminated = a and b
            else:
                raise ModelError("unknown statement " + k)
        return terminated

    def call(self, path, inputs, budget=100000, handlers=None, verifiers=None):
        fuel = [budget, dict(handlers or {}), dict(verifiers or {})]
        try:
            return self._call(path, inputs, fuel, 0)
        except (KeyError, TypeError, IndexError, RecursionError) as e:
            raise ModelError("execution failed: " + str(e)) from e

    def _tick(self, fuel):
        fuel[0] -= 1
        require(fuel[0] >= 0, "execution budget exhausted")

    def _call(self, path, inputs, fuel, depth):
        require(depth < 80, "call depth exceeded")
        self._tick(fuel)
        f = self.lookup("functions", path)
        require(set(inputs) == set(f["inputs"]), "input fields " + path)
        for n, t in f["inputs"].items():
            require(self.valid(inputs[n], t), "input type " + n)
        origin = self.origins["functions", path]
        entry = self._snapshots[self.selected]["functions"][path]
        applicable = []
        for source in sorted(entry["supersedes"] | {origin}):
            if source not in self._contract_systems:
                self._contract_systems[source] = System(self.declarations, source)
            anchor = self._contract_systems[source]
            contract = anchor.lookup("functions", path)
            in_domain = set(inputs) == set(contract["inputs"]) and all(
                anchor.valid(inputs[n], t) for n, t in contract["inputs"].items())
            if not in_domain and source != origin: continue
            require(in_domain, "input domain " + path)
            require(all(anchor._eval(x, inputs, fuel, depth) for x in contract["requires"]),
                    "precondition " + path)
            applicable.append((anchor, contract))
        value = self._block(f["body"], deepcopy(inputs), fuel, depth)
        for anchor, contract in applicable:
            require(anchor.valid(value, contract["result"]), "source result type " + path)
            require(all(anchor._eval(x, {**inputs, "result": value}, fuel, depth)
                        for x in contract["ensures"]), "postcondition " + path)
        require(self.valid(value, f["result"]), "result type " + path)
        return value

    def _block(self, body, scope, fuel, depth):
        for s in body:
            self._tick(fuel)
            k, v = next(iter(s.items()))
            if k == "let":
                n, ex = v
                scope[n] = self._eval(ex, scope, fuel, depth)
            elif k == "perform":
                handler = fuel[1].get(v["capability"])
                if handler is None:
                    value = {"tag": "failed", "value": "capability_denied"}
                else:
                    args = {n: self._eval(v["args"][n], scope, fuel, depth) for n in sorted(v["args"])}
                    try:
                        value = handler(v["instruction"], deepcopy(args))
                        value = deepcopy(value) if self.valid(value, v["result"]) else {
                            "tag": "unknown", "value": "invalid_host_response"}
                    except Exception:
                        value = {"tag": "unknown", "value": "host_failure_after_dispatch"}
                scope[v["bind"]] = value
            elif k == "verify":
                verifier = fuel[2].get(v["capability"])
                if verifier is None:
                    value = {"tag": "unknown", "value": "verifier_denied"}
                else:
                    request = {"target": self._eval(v["target"], scope, fuel, depth),
                               "context": {n: self._eval(v["context"][n], scope, fuel, depth)
                                           for n in sorted(v["context"])},
                               "criteria": list(v["criteria"])}
                    try:
                        value = self._verify_response(request, verifier(deepcopy(request)))
                    except Exception:
                        value = {"tag": "unknown", "value": "verifier_failure"}
                scope[v["bind"]] = value
            elif k == "return":
                return self._eval(v, scope, fuel, depth)
            elif k == "if":
                cond, yes, no = v
                branch = yes if self._eval(cond, scope, fuel, depth) else no
                result = self._block(branch, dict(scope), fuel, depth)
                if result is not _NO_RETURN:
                    return result
        return _NO_RETURN

    @staticmethod
    def _verify_response(request, response):
        unknown = {"tag": "unknown", "value": "invalid_or_unbound_evidence"}
        if type(response) is not dict or set(response) != {"target", "context", "checks"}: return unknown
        if not equal_values(request["target"], response["target"]): return unknown
        if not equal_values(request["context"], response["context"]): return unknown
        if type(response["checks"]) is not list: return unknown
        checks = {}
        for item in response["checks"]:
            if type(item) is not dict or set(item) != {"criterion", "verdict", "evidence"}: return unknown
            criterion, verdict, evidence = item["criterion"], item["verdict"], item["evidence"]
            if type(criterion) is not str or criterion in checks or criterion not in request["criteria"]: return unknown
            if type(verdict) is not str or verdict not in ("pass", "fail", "unknown"): return unknown
            if type(evidence) is not dict or set(evidence) != {"reference", "finding"}: return unknown
            if any(type(x) is not str or not x.strip() for x in evidence.values()): return unknown
            checks[criterion] = item
        if set(checks) != set(request["criteria"]): return unknown
        ordered = [checks[c] for c in request["criteria"]]
        verdicts = {c["verdict"] for c in ordered}
        tag = "fail" if "fail" in verdicts else "unknown" if "unknown" in verdicts else "pass"
        return {"tag": tag, "value": json.dumps(ordered, ensure_ascii=False, sort_keys=True)}

    def _eval(self, e, scope, fuel, depth):
        self._tick(fuel)
        k, v = next(iter(e.items()))
        ev = lambda x: self._eval(x, scope, fuel, depth)
        if k == "literal" or k == "enum":
            return deepcopy(v if k == "literal" else v[1])
        if k == "var": return scope[v]
        if k == "record": return {n: ev(ex) for n, ex in v[1].items()}
        if k == "get": return ev(v[0])[v[1]]
        if k == "list": return [ev(x) for x in v[1]]
        if k in ("is", "as"):
            value = ev(v[0])
            matches = self.valid(value, v[1])
            if k == "is": return matches
            require(matches, "invalid union projection")
            return value
        if k == "call": return self._call(v[0], {n: ev(ex) for n, ex in v[1].items()}, fuel, depth+1)
        if k == "all":
            xs, n, test = v
            return all(self._eval(test, {**scope, n: x}, fuel, depth) for x in ev(xs))
        op, args = v
        if op == "and": return all(ev(x) for x in args)
        if op == "or": return any(ev(x) for x in args)
        a = [ev(x) for x in args]
        if op == "add": return a[0] + a[1]
        if op == "sub": return a[0] - a[1]
        if op == "lt": return a[0] < a[1]
        if op == "eq": return equal_values(a[0], a[1])
        if op == "not": return not a[0]
        if op == "len": return len(a[0])
        if op == "unique": return unique(a[0])
        if op == "at": return a[0][a[1]]
        if op == "append": return a[0] + [a[1]]
        if op == "keys": return list(a[0])
        if op == "values": return list(a[0].values())
        if op == "has": return a[1] in a[0]
        if op == "coalesce": return a[1] if a[0] is None else a[0]
        if op == "contains": return any(equal_values(a[1], x) for x in a[0])
        raise ModelError("unknown operator " + op)

_NO_RETURN = object()
