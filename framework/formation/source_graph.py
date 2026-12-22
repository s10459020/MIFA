"""Validate source declarations and return a source-before-child traversal."""
def source_order(parents, roots):
    ordered, active, complete = [], set(), set()

    def visit(module):
        if module not in parents:
            raise ValueError("unknown module " + str(module))
        if module in active:
            raise ValueError("inheritance cycle: " + str(module))
        if module in complete:
            return
        sources = parents[module]
        if (not isinstance(sources, list) or
            not all(isinstance(p, str) for p in sources) or
            len(sources) != len(set(sources))):
            raise ValueError("parent list " + str(module))
        active.add(module)
        for parent in sources:
            visit(parent)
        active.remove(module)
        complete.add(module)
        ordered.append(module)

    for root in roots:
        visit(root)
    return ordered
