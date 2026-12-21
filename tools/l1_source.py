"""Read authoritative L1 and discover L2 files. Projections exist only in memory."""
import json


def module_paths(current):
    files = {p.relative_to(current).as_posix(): json.loads(p.read_text())
             for p in (current / 'modules').rglob('*.json') if p.is_file()}
    by_name = {v['module']: k for k, v in files.items()}
    if len(by_name) != len(files):
        raise ValueError('duplicate module name')
    ordered, visiting, visited = [], set(), set()
    def visit(path):
        if path in visiting:
            raise ValueError('module dependency cycle')
        if path in visited:
            return
        visiting.add(path)
        for parent in files[path]['parents']:
            if parent not in by_name:
                raise ValueError('missing parent: ' + parent)
            visit(by_name[parent])
        visiting.remove(path)
        visited.add(path)
        ordered.append(path)
    for path in sorted(files, reverse=True):
        visit(path)
    return ordered


def expand_signatures(l1):
    """Project ordered parameter declarations for the existing static checker."""
    for group in (l1['types']['constructors'], l1['expressions'], l1['effects']):
        for sig in group.values():
            params = sig.pop('parameters')
            names = [p['name'] for p in params]
            if len(names) != len(set(names)):
                raise ValueError('duplicate parameter name')
            sig['inputs'] = {p['name']: p['type'] for p in params}
            optional = [p['name'] for p in params if p.get('optional')]
            if optional:
                sig['optional'] = optional
            if sig['form'] == 'array':
                sig['order'] = names
    return l1


def load_projection(current):
    l1 = expand_signatures(json.loads((current / 'principles.json').read_text()))
    l1['modules'] = module_paths(current)
    return l1


def collapse_projection(l1):
    """Convert a checker projection back to the stored form for schema tests."""
    from copy import deepcopy
    raw = deepcopy(l1)
    raw.pop('modules', None)
    for group in (raw['types']['constructors'], raw['expressions'], raw['effects']):
        for sig in group.values():
            inputs = sig.pop('inputs')
            order = sig.pop('order', list(inputs))
            optional = sig.pop('optional', [])
            sig['parameters'] = [dict(name=n, type=inputs.get(n),
                                      **({'optional': True} if n in optional else {}))
                                 for n in order]
    return raw


def collapse_projection(l1):
    """Convert a checker projection back to the stored form for schema tests."""
    from copy import deepcopy
    raw = deepcopy(l1)
    raw.pop('modules', None)
    for group in (raw['types']['constructors'], raw['expressions'], raw['effects']):
        for sig in group.values():
            inputs = sig.pop('inputs')
            order = sig.pop('order', list(inputs))
            optional = sig.pop('optional', [])
            sig['parameters'] = [dict(name=n, type=inputs.get(n),
                                      **({'optional': True} if n in optional else {}))
                                 for n in order]
    return raw
