"""Validate L1 against the L1 JSON Schema and check module paths."""
import argparse
import json
from pathlib import Path
from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from validate_links import validate_links
from l1_source import load_projection, module_paths

ROOT = Path(__file__).resolve().parents[1]
CURRENT = ROOT / "framework" / "current"
BASELINE = ROOT / "framework" / "current" / "l1.schema.json"

def validate_document(l1, schema):
    return [f"{e.json_path}: {e.message}"
            for e in Draft202012Validator(schema).iter_errors(l1)]

def validate_module_files(current, declared):
    """Require the declared modules to match the current module directory."""
    expected = set(declared)
    actual = {p.relative_to(current).as_posix() for p in (current / "modules").rglob("*.json") if p.is_file()}
    return ([f"undeclared module: {p}" for p in sorted(actual - expected)] +
            [f"missing module: {p}" for p in sorted(expected - actual)])


def validate(instance=None):
    try:
        l1 = json.loads((CURRENT / "principles.json").read_text())
        schema = json.loads(BASELINE.read_text())
        Draft202012Validator.check_schema(schema)
        errors = validate_document(l1, schema)
        if errors:
            return errors
        l1 = load_projection(CURRENT)
        errors.extend(validate_module_files(CURRENT, l1["modules"]))
        modules = []
        for source in l1["modules"]:
            path = (CURRENT / source).resolve()
            if not path.is_relative_to(CURRENT.resolve()) or not path.is_file():
                errors.append(f"invalid or missing L2 source: {source}")
            else:
                modules.append(json.loads(path.read_text()))
        if not errors:
            errors.extend(validate_links(l1, modules))
        if instance:
            data = json.loads(Path(instance).read_text())
            if not isinstance(data, dict):
                errors.append("L3 instance must be an object")
            elif "modes" in data:
                errors.append("L3 modes are unsupported")
        return errors
    except (OSError, ValueError, KeyError, TypeError, SchemaError) as exc:
        return [f"validation failed: {exc}"]

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--instance")
    args = parser.parse_args()
    errors = validate(args.instance)
    print(json.dumps({"valid": not errors, "errors": errors}, ensure_ascii=False, indent=2))
    raise SystemExit(bool(errors))
