"""Static checks of L2 references against the current L1 declarations."""
import re
from signature_rules import bind_arguments


def validate_module_sections(module):
    """Reject definitions placed outside their declared module sections."""
    allowed = {"module", "parents", "definition", "function", "constraint", "task_types"}
    errors = [f"undeclared module section: {k}" for k in sorted(set(module) - allowed)]
    for section, keys in {"definition": {"elements", "relations"},
                          "function": {"operations", "entry"},
                          "constraint": {"rules"}}.items():
        errors.extend(f"undeclared {section} member: {k}"
                      for k in sorted(set(module.get(section, {})) - keys))
    return errors


def validate_links(l1, modules):
    errors = []
    def fail(where, message):
        errors.append(f"{where}: {message}")

    vocabulary = set(l1["types"]["primitives"]) | set(l1["types"]["categories"])
    for group in (l1["types"]["constructors"], l1["expressions"], l1["effects"]):
        for name, sig in group.items():
            inputs = set(sig["inputs"])
            if not set(sig.get("optional", [])) <= inputs:
                fail(name, "unknown optional parameter")
            if not set(sig["inputs"].values()) | {sig["returns"]} <= vocabulary:
                fail(name, "unknown signature type")
            if sig["form"] == "array" and set(sig["order"]) != inputs:
                fail(name, "order must name each input")
            if sig["form"] == "value" and (len(inputs) != 1 or sig.get("optional")):
                fail(name, "value requires one mandatory input")

    by_name = {}
    ids = {}
    kinds = {}
    prefixes = l1["definition_rules"]["identifier"]["prefixes"]
    for m in modules:
        name = m["module"]
        for error in validate_module_sections(m):
            fail(name, error)
        if name in by_name:
            fail(name, "duplicate module")
        by_name[name] = m
        for kind, entries in (
            ("Element", m["definition"]["elements"]),
            ("Relation", m["definition"]["relations"]),
            ("Function", m["function"]["operations"]),
            ("Constraint", m["constraint"]["rules"]),
        ):
            for entry in entries:
                ident = entry["id"]
                if not re.fullmatch(r"[A-Z][0-9]{3}", ident) or ident[1:] == "000" or prefixes.get(ident[0]) != kind:
                    fail(name, f"invalid {kind} id {ident}")
                if ident in ids:
                    fail(name, f"duplicate id {ident}")
                ids[ident] = entry
                kinds[ident] = kind

    def check_ref(where, ident, kind, available):
        if ident not in available or kinds.get(ident) != kind:
            fail(where, f"expected effective {kind}: {ident}")

    def check_type(where, spec, available):
        if isinstance(spec, str):
            if spec not in l1["types"]["primitives"]:
                fail(where, f"unknown type {spec}")
        elif isinstance(spec, dict) and len(spec) == 1:
            name, value = next(iter(spec.items()))
            if name == "ref":
                check_ref(where, value, "Element", available)
            elif name == "optional":
                check_type(where, value, available)
            elif name == "enum":
                if not isinstance(value, list) or not value or len(set(value)) != len(value):
                    fail(where, "invalid enum")
            else:
                fail(where, f"unknown type constructor {name}")
        else:
            fail(where, "invalid type")

    def expression(where, expr, available):
        if isinstance(expr, list):
            for item in expr:
                expression(where, item, available)
        elif isinstance(expr, dict):
            if len(expr) != 1:
                fail(where, "invalid expression")
                return
            name, args = next(iter(expr.items()))
            if name not in l1["expressions"]:
                fail(where, f"unknown expression {name}")
                return
            try:
                bind_arguments(l1["expressions"][name], args)
            except ValueError as exc:
                fail(where, f"{name}: {exc}")
                return
            if name in ("size", "unique"):
                check_ref(where, args, "Element", available)
            elif name == "incoming_count":
                check_ref(where, args["relation"], "Relation", available)
            elif name == "acyclic":
                check_ref(where, args, "Relation", available)
            elif name in ("all", "count", "sum"):
                check_ref(where, args["relation"], "Relation", available)
                if "where" in args:
                    expression(where, args["where"], available)
            else:
                for arg in (args.values() if isinstance(args, dict) else [args]):
                    expression(where, arg, available)

    for m in modules:
        chain, seen, visiting = [], set(), set()
        def visit(name):
            if name in visiting:
                fail(m["module"], "parent cycle")
                return
            if name in seen:
                return
            if name not in by_name:
                fail(m["module"], f"missing parent {name}")
                return
            mod = by_name[name]
            parents = mod.get("parents")
            if not isinstance(parents, list) or len(parents) != len(set(parents)):
                fail(name, "parents must be a unique list")
                return
            visiting.add(name)
            for parent in parents:
                visit(parent)
            visiting.remove(name)
            seen.add(name)
            chain.append(mod)
        visit(m["module"])
        # A declared parent must contribute a definition or function actually used here.
        used = set()
        def collect(value):
            if isinstance(value, str):
                if value in ids:
                    used.add(value)
            elif isinstance(value, list):
                for item in value:
                    collect(item)
            elif isinstance(value, dict):
                for key, item in value.items():
                    if key in ids:
                        used.add(key)
                    collect(item)
        for section in ("definition", "function", "constraint"):
            # Declarations are not references.
            for group in m[section].values():
                if isinstance(group, list):
                    for entry in group:
                        if isinstance(entry, dict):
                            collect({k: v for k, v in entry.items() if k != "id"})
        for parent in m.get("parents", []):
            if parent in by_name:
                supplied = {x["id"] for group in (
                    by_name[parent]["definition"]["elements"],
                    by_name[parent]["definition"]["relations"],
                    by_name[parent]["function"]["operations"])
                    for x in group}
                if not supplied & used:
                    fail(m["module"], f"parent {parent} has no used element or function")
        available = {entry["id"] for mod in chain for group in (
            mod["definition"]["elements"], mod["definition"]["relations"],
            mod["function"]["operations"], mod["constraint"]["rules"]) for entry in group}
        if "modes" in m:
            fail(m["module"], "modes are unsupported")
        def effective_ref(owner, target):
            if target not in available:
                fail(f"{m['module']}:{owner}", f"unavailable reference {target}")
        def type_refs(owner, spec):
            if isinstance(spec, dict):
                if "ref" in spec:
                    effective_ref(owner, spec["ref"])
                elif "optional" in spec:
                    type_refs(owner, spec["optional"])
        def expr_refs(owner, value):
            if isinstance(value, list):
                for v in value:
                    expr_refs(owner, v)
            elif isinstance(value, dict):
                for key, v in value.items():
                    if key in ("size", "unique", "acyclic"):
                        effective_ref(owner, v)
                    elif key == "incoming_count":
                        effective_ref(owner, v["relation"])
                    elif key in ("all", "count", "sum"):
                        effective_ref(owner, v["relation"])
                        if "where" in v:
                            expr_refs(owner, v["where"])
                    else:
                        expr_refs(owner, v)
        for mod in chain:
            for e in mod["definition"]["elements"]:
                for spec in e["attrs"].values():
                    type_refs(e["id"], spec)
            for r in mod["definition"]["relations"]:
                effective_ref(r["id"], r["from"])
                effective_ref(r["id"], r["to"])
            for op in mod["function"]["operations"]:
                for spec in op["inputs"].values():
                    type_refs(op["id"], spec)
                for effect in op.get("effects", []):
                    name, arg = next(iter(effect.items()))
                    if name == "create":
                        effective_ref(op["id"], arg["type"])
                    elif name in ("link", "unlink"):
                        effective_ref(op["id"], arg[0])
                    elif name == "delete_all":
                        effective_ref(op["id"], arg)
                if "return" in op:
                    if "collection" in op["return"]:
                        effective_ref(op["id"], op["return"]["collection"])
                    else:
                        expr_refs(op["id"], op["return"])
                if "flow" in op:
                    for node in op["flow"]["steps"]:
                        for target in node.get("allowed", []) + node.get("sources", []):
                            effective_ref(op["id"], target)
                        for target, cond in node.get("conditions", {}).items():
                            effective_ref(op["id"], target)
                            expr_refs(op["id"], cond)
            for rule in mod["constraint"]["rules"]:
                if "operation" in rule:
                    effective_ref(rule["id"], rule["operation"])
                expr_refs(rule["id"], rule["require"])
        for e in m["definition"]["elements"]:
            for spec in e["attrs"].values():
                check_type(e["id"], spec, available)
        for r in m["definition"]["relations"]:
            for end in ("from", "to"):
                check_ref(r["id"], r[end], "Element", available)
                match = re.fullmatch(r"(\d+)\.\.(\d+|\*)", r[end + "_card"])
                if not match or (match[2] != "*" and int(match[1]) > int(match[2])):
                    fail(r["id"], "invalid cardinality")
        for op in m["function"]["operations"]:
            ident = op["id"]
            for spec in op["inputs"].values():
                check_type(ident, spec, available)
            if "return" in op and "collection" in op["return"]:
                check_ref(ident, op["return"]["collection"], "Element", available)
            elif "return" in op:
                expression(ident, op["return"], available)
            for effect in op.get("effects", []):
                name, args = next(iter(effect.items()))
                if name not in l1["effects"]:
                    fail(ident, f"unknown effect {name}")
                else:
                    try:
                        bind_arguments(l1["effects"][name], args)
                    except ValueError as exc:
                        fail(ident, f"{name}: {exc}")
                        continue
                if name == "create":
                    check_ref(ident, args["type"], "Element", available)
                elif name in ("link", "unlink"):
                    check_ref(ident, args[0], "Relation", available)
                elif name == "delete_all":
                    check_ref(ident, args, "Element", available)
                elif name == "set" and isinstance(args[1], dict):
                    expression(ident, args[1], available)
            if "flow" in op:
                flow = op["flow"]
                nodes = {n["id"]: n for n in flow["steps"]}
                if len(nodes) != len(flow["steps"]) or flow["entry"] not in nodes:
                    fail(ident, "invalid flow nodes or entry")
                for n in nodes.values():
                    targets = [n[k] for k in ("next", "success", "failure") if k in n]
                    targets.extend(n.get("branches", {}).values())
                    if any(t not in nodes for t in targets):
                        fail(ident, f"unknown flow target at {n['id']}")
                    for target in n.get("allowed", []):
                        check_ref(ident, target, "Function", available)
                    for source in n.get("sources", []):
                        if source not in available or kinds[source] not in ("Element", "Relation"):
                            fail(ident, f"invalid flow source {source}")
                    for target, cond in n.get("conditions", {}).items():
                        check_ref(ident, target, "Function", available)
                        if target not in n.get("allowed", []):
                            fail(ident, f"condition for unlisted function {target}")
                        expression(ident, cond, available)
        for rule in m["constraint"]["rules"]:
            if "operation" in rule:
                check_ref(rule["id"], rule["operation"], "Function", available)
            expression(rule["id"], rule["require"], available)
        for entry in m["function"].get("entry", []):
            check_ref(m["module"], entry["element"], "Element", available)
            element = ids.get(entry["element"], {})
            attr = element.get("attrs", {}).get(entry["attribute"], {})
            if not isinstance(attr, dict) or not set(entry["cases"]) <= set(attr.get("enum", [])):
                fail(m["module"], "entry cases must match attribute enum")
            for sequence in entry["cases"].values():
                for target in sequence:
                    check_ref(m["module"], target, "Function", available)
    return errors
