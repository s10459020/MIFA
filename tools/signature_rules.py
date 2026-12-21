"""Resolve an L1 signature to named arguments using its declared form."""


def bind_arguments(signature, payload):
    inputs = signature["inputs"]
    optional = set(signature.get("optional", []))
    if not optional <= set(inputs):
        raise ValueError("unknown optional parameter")
    form = signature["form"]
    if form == "record":
        if not isinstance(payload, dict) or not set(payload) <= set(inputs):
            raise ValueError("invalid record")
        if not set(inputs) - optional <= set(payload):
            raise ValueError("missing required parameter")
        return dict(payload)
    if form == "value":
        if len(inputs) != 1 or optional:
            raise ValueError("value requires one mandatory parameter")
        return {next(iter(inputs)): payload}
    if form == "array":
        order = signature.get("order", [])
        if len(order) != len(inputs) or set(order) != set(inputs):
            raise ValueError("invalid parameter order")
        if len(order) == 1 and inputs[order[0]] == "BoolList":
            if not isinstance(payload, list):
                raise ValueError("expected boolean expression list")
            return {order[0]: payload}
        if not isinstance(payload, list) or len(payload) != len(order) or optional:
            raise ValueError("invalid positional arguments")
        return dict(zip(order, payload))
    raise ValueError("unknown signature form")
