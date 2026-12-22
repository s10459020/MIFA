"""Finite deterministic operation protocols. Safety only, without liveness claims."""
from collections import deque
from dataclasses import dataclass
import unittest

@dataclass
class Protocol:
    initial: str
    transitions: dict

def compatible(required, offered):
    """Every operation sequence allowed by required must be accepted by offered."""
    queue=deque([(required.initial,offered.initial,())])
    seen=set()
    while queue:
        r,o,trace=queue.popleft()
        if (r,o) in seen: continue
        seen.add((r,o))
        for (source,operation),target in required.transitions.items():
            if source != r: continue
            key=(o,operation)
            if key not in offered.transitions: return trace+(operation,)
            queue.append((target,offered.transitions[key],trace+(operation,)))
    return None

normal=Protocol('closed',{('closed','open'):'open',('open','write'):'open',
                          ('open','close'):'closed'})
limited=Protocol('closed',{('closed','open'):'open',('open','write'):'written',
                           ('written','close'):'closed',('open','close'):'closed'})

class ProtocolTests(unittest.TestCase):
    def test_same_protocol(self):
        self.assertIsNone(compatible(normal,normal))
    def test_missing_repeat(self):
        self.assertEqual(compatible(normal,limited),('open','write','write'))
    def test_extra_operations(self):
        wider=Protocol(normal.initial,{**normal.transitions,('closed','reset'):'closed'})
        self.assertIsNone(compatible(normal,wider))
        self.assertEqual(compatible(wider,normal),('reset',))
    def test_no_initial_operation(self):
        self.assertEqual(compatible(normal,Protocol('empty',{})),('open',))
    def test_state_renaming(self):
        renamed=Protocol('a',{('a','open'):'b',('b','write'):'b',('b','close'):'a'})
        self.assertIsNone(compatible(normal,renamed))

if __name__=='__main__': unittest.main(verbosity=2)
