"""Read model documents without duplicate mapping keys."""
import json
from pathlib import Path
import yaml

def pairs(items):
    result = {}
    for key, value in items:
        if key in result: raise ValueError("duplicate key: " + str(key))
        result[key] = value
    return result

class Loader(yaml.SafeLoader):
    pass

def mapping(loader, node):
    return pairs((loader.construct_object(k), loader.construct_object(v)) for k, v in node.value)

Loader.add_constructor("tag:yaml.org,2002:map", mapping)

def read(path):
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json": return json.loads(text, object_pairs_hook=pairs)
    if path.suffix in (".yaml", ".yml"):
        try:
            if any(isinstance(t, (yaml.tokens.AnchorToken, yaml.tokens.AliasToken, yaml.tokens.TagToken))
                   for t in yaml.scan(text)):
                raise ValueError("YAML anchors, aliases and explicit tags are unsupported")
            return yaml.load(text, Loader=Loader)
        except yaml.YAMLError as exc:
            raise ValueError("invalid YAML: " + str(exc)) from exc
    raise ValueError("unsupported document format: " + path.suffix)
