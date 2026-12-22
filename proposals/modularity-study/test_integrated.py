import json
from pathlib import Path
import unittest
from integrated import Engine, load, compatible_contract, expression, Invalid

class IntegratedTests(unittest.TestCase):
    def setUp(self):
        self.model=json.loads(Path(__file__).with_name('integrated.json').read_text())
    def test_refinement_and_execution(self):
        e=Engine(self.model)
        self.assertIsNone(compatible_contract(self.model['contracts']['Need'],self.model['contracts']['Supply']))
        self.assertEqual(e.run('Order','order','buy',{'qty':1}),1)
        self.assertEqual(e.state['Stock']['stock'],1)
        self.assertEqual([x[2] for x in e.trace],['buy','open','reserve','close'])
        self.assertEqual(e.run('Order','order','buy',{'qty':1}),1)
        self.assertEqual(e.state['Stock']['stock'],0)
    def test_stronger_precondition(self):
        self.model['contracts']['Supply']['operations']['reserve']['pre']='arg_qty == 1 and arg_qty <= before_stock'
        with self.assertRaisesRegex(Invalid,'stronger precondition'): Engine(self.model)
    def test_wrong_effect(self):
        self.model['contracts']['Supply']['operations']['reserve']['post']='result == arg_qty and after_stock == before_stock'
        with self.assertRaisesRegex(Invalid,'unexpected outcome'): Engine(self.model)
    def test_protocol_incompatible(self):
        self.model['contracts']['Supply']['protocol']['transitions']=[['closed','open','open'],['open','close','closed']]
        with self.assertRaisesRegex(Invalid,'protocol mismatch'): Engine(self.model)
    def test_sequence_guard(self):
        e=Engine(self.model)
        with self.assertRaisesRegex(Invalid,'out of sequence'):
            e.run('Stock','inventory','reserve',{'qty':1})
        self.assertEqual(e.state['Stock']['stock'],2)
    def test_implementation_violation_rolls_back(self):
        self.model['modules']['Stock']['bodies']['inventory.reserve'][0]['value']='local_stock'
        e=Engine(self.model)
        with self.assertRaisesRegex(Invalid,'postcondition'): e.run('Order','order','buy',{'qty':1})
        self.assertEqual(e.state['Stock']['stock'],2)
        self.assertEqual(e.sessions['Stock','inventory'],'closed')
        self.assertEqual(e.trace,[])
    def test_nested_failure_rolls_back(self):
        self.model['modules']['Order']['bodies']['order.buy'][-1]={'return':'0'}
        e=Engine(self.model)
        with self.assertRaisesRegex(Invalid,'postcondition'): e.run('Order','order','buy',{'qty':1})
        self.assertEqual(e.state['Stock']['stock'],2)
        self.assertEqual(e.required_sessions['Order','inventory'],'closed')
    def test_missing_binding(self):
        self.model['bindings']=[]
        with self.assertRaisesRegex(Invalid,'unbound'): Engine(self.model)
    def test_undeclared_call(self):
        self.model['modules']['Order']['bodies']['order.buy'][0]['call']='hidden.open'
        with self.assertRaisesRegex(Invalid,'undeclared'): Engine(self.model).run('Order','order','buy',{'qty':1})
    def test_insufficient_stock(self):
        e=Engine(self.model)
        e.run('Order','order','buy',{'qty':2})
        with self.assertRaisesRegex(Invalid,'precondition'): e.run('Order','order','buy',{'qty':1})
        self.assertEqual(e.state['Stock']['stock'],0)
    def test_impossible_post(self):
        self.model['contracts']['Supply']['operations']['open']['post']='False'
        with self.assertRaisesRegex(Invalid,'no result'): Engine(self.model)
    def test_reject_unsafe_expression(self):
        with self.assertRaises(Invalid): expression('__import__("os")',{})
    def test_no_hidden_state_access(self):
        self.model['modules']['Order']['bodies']['order.buy'][0]={'return':'local_stock'}
        with self.assertRaisesRegex(Invalid,'unsupported expression'):
            Engine(self.model).run('Order','order','buy',{'qty':1})

if __name__=='__main__': unittest.main(verbosity=2)
