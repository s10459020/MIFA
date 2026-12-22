"""Finite relational contract refinement. Observations include public state."""
from dataclasses import dataclass
from itertools import product
import unittest

STOCK = range(3)
QUANTITY = range(3)
DOMAIN = tuple(product(STOCK, QUANTITY))

@dataclass
class Contract:
    # Missing key means input is outside the precondition.
    outcomes: dict

def contract(pre, post):
    return Contract({(s,q): frozenset(post(s,q)) for s,q in DOMAIN if pre(s,q)})

def refinement(required, offered):
    """Return finite-domain counterexamples. Empty means refinement on this domain."""
    failures=[]
    for point, allowed in required.outcomes.items():
        if not allowed:
            failures.append((point,'invalid required contract'))
            continue
        actual=offered.outcomes.get(point)
        if actual is None:
            failures.append((point,'stronger precondition'))
        elif not actual:
            failures.append((point,'no guaranteed outcome'))
        elif not actual <= allowed:
            failures.append((point,'unexpected outcome'))
    return failures

def verify(spec, implementation):
    failures=[]
    for (stock,qty), allowed in spec.outcomes.items():
        for hidden in (0,1):
            result=implementation(stock,qty,hidden)
            if result not in allowed:
                failures.append(((stock,qty,hidden),result))
    return failures

required=contract(lambda s,q: 1 <= q <= s, lambda s,q: [('ok',s-q)])
broader=contract(lambda s,q: 0 <= q <= s, lambda s,q: [('ok',s-q)])
stronger=contract(lambda s,q: 1 <= q < s, lambda s,q: [('ok',s-q)])
wrong_effect=contract(lambda s,q: 1 <= q <= s, lambda s,q: [('ok',s-1)])

class RefinementTests(unittest.TestCase):
    def test_weaker_precondition(self):
        self.assertEqual(refinement(required,broader),[])
    def test_stronger_precondition(self):
        self.assertIn(((2,2),'stronger precondition'),refinement(required,stronger))
    def test_same_result_wrong_effect(self):
        self.assertIn(((2,2),'unexpected outcome'),refinement(required,wrong_effect))
    def test_missing_outcome(self):
        broken=Contract(dict(broader.outcomes))
        broken.outcomes[(2,2)]=frozenset()
        self.assertIn(((2,2),'no guaranteed outcome'),refinement(required,broken))
    def test_hidden_state_implementation(self):
        self.assertEqual(verify(broader,lambda s,q,h:('ok',s-q)),[])
        self.assertTrue(verify(broader,lambda s,q,h:('ok',s-q if h==0 else s)))
    def test_nondeterministic_post_strengthening(self):
        permissive=contract(lambda s,q: 1 <= q <= s,
                            lambda s,q:[('ok',s-q),('retry',s)])
        self.assertEqual(refinement(permissive,required),[])
        self.assertTrue(refinement(required,permissive))
    def test_sequence_preserves_public_state(self):
        stock=2
        for q in (1,1):
            result=('ok',stock-q)
            self.assertIn(result,required.outcomes[(stock,q)])
            stock=result[1]
        self.assertEqual(stock,0)

if __name__=='__main__': unittest.main(verbosity=2)
