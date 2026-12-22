import json
from pathlib import Path
import tempfile
import unittest
from runner import load
from simulation import Invalid

class DeclarativeTests(unittest.TestCase):
    def setUp(self):
        self.model=json.loads(Path(__file__).with_name('model.json').read_text())
    def load_model(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'model.json'
            p.write_text(json.dumps(self.model))
            return load(p)
    def test_declared_composition(self):
        s=self.load_model()
        self.assertEqual(s.run('Order','quote',(3,)),7)
        self.assertEqual(s.trace,[('Order','quote'),('Price','total')])
        self.assertEqual(s.state['Price']['calls'],1)
    def test_missing_binding(self):
        self.model['bindings']=[]
        with self.assertRaises(Invalid): self.load_model()
    def test_wrong_contract(self):
        self.model['modules']['Order']['requires']['total']='Quote'
        with self.assertRaises(Invalid): self.load_model()
    def test_undeclared_call_rolls_back(self):
        self.model['modules']['Order']['bodies']['quote'][0]['call']='secret'
        s=self.load_model()
        with self.assertRaises(Invalid): s.run('Order','quote',(1,))
        self.assertEqual(s.state['Price']['calls'],0)
    def test_invalid_result_rolls_back(self):
        self.model['modules']['Order']['bodies']['quote'][-1]={'return':'bad'}
        s=self.load_model()
        with self.assertRaises(Invalid): s.run('Order','quote',(1,))
        self.assertEqual(s.state['Price']['calls'],0)

if __name__=='__main__': unittest.main()
