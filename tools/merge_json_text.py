"""Reference implementation of the L1 merge expression."""
import json


def merge_json_text(existing, incoming):
    def parse(value):
        if value is None:
            return None
        obj = json.loads(value)
        if not isinstance(obj, dict):
            raise ValueError("expected JSON object")
        return obj
    if incoming is None:
        return existing
    old, new = parse(existing), parse(incoming)
    if old is None and new is None:
        return None
    result = dict(old or {})
    for key, value in (new or {}).items():
        if key == "sections":
            sections = {}
            for section in result.get(key, []) + value:
                ident = section["id"]
                if ident in sections and sections[ident] != section:
                    raise ValueError("section conflict")
                sections[ident] = section
            result[key] = list(sections.values())
        elif key in result and result[key] != value:
            raise ValueError("field conflict")
        else:
            result[key] = value
    return json.dumps(result, ensure_ascii=False)
