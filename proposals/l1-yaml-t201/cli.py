"""Validate or execute the YAML candidate."""
import argparse
from pathlib import Path
import sys
import yaml
from engine import Engine, Invalid, load, loads

ROOT = Path(__file__).resolve().parent

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--modules', type=Path, default=ROOT / 'examples')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('check')
    run = commands.add_parser('run')
    run.add_argument('system')
    run.add_argument('function')
    run.add_argument('--inputs', required=True, help='YAML mapping of arguments')
    run.add_argument('--budget', type=int, default=100000)
    args = parser.parse_args()
    try:
        paths = sorted(args.modules.glob('*.yaml'))
        if not paths:
            raise Invalid('no module documents')
        engine = Engine(load(ROOT / 'schema.yaml'), load(ROOT / 'rules.yaml'), [load(p) for p in paths])
        for name in sorted(engine.modules):
            engine.form(name)
        if args.command == 'check':
            result = {'formed': sorted(engine.modules)}
        else:
            result = {'result': engine.run(args.system, args.function, loads(args.inputs), args.budget)}
        print(yaml.safe_dump(result, allow_unicode=True, sort_keys=False), end='')
        return 0
    except (Invalid, OSError, yaml.YAMLError) as error:
        print(str(error), file=sys.stderr)
        return 1

if __name__ == '__main__':
    sys.exit(main())
