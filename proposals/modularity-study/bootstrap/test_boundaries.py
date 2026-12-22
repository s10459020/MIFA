import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from .test_bootstrap import fixtures
from .kernel import Kernel, Fault

class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.d,_=fixtures()
        self.d.update(json.loads(Path(__file__).with_name('boundaries.json').read_text()))
    def test_explicit_error_and_recovery(self):
        k=Kernel(self.d)
        bad=k.call('checked_amount_example',[-1])
        self.assertEqual(bad,{'ok':False,'error':'negative'})
        self.assertEqual(k.call('recover_example',[bad]),0)
        with self.assertRaises(Fault): k.call('recover_example',[{}])
    def test_fifo_and_duplicate_delivery(self):
        k=Kernel(self.d)
        initial={'total':0,'queue':[]}
        s=k.call('enqueue_example',[initial,2])
        s=k.call('enqueue_example',[s,3])
        self.assertEqual(initial,{'total':0,'queue':[]})
        s=k.call('consume_example',[s])['state']
        self.assertEqual(s,{'total':2,'queue':[3]})
        s=k.call('enqueue_example',[s,2])
        for _ in range(2): s=k.call('consume_example',[s])['state']
        self.assertEqual(s['total'],7)  # FIFO alone does not deduplicate.
    def test_self_interpret_boundary(self):
        k=Kernel(self.d,10000000)
        s={'total':0,'queue':[2,3]}
        direct=k.call('consume_example',[s])
        body=self.d['consume_example']['body']
        self.assertEqual(k.call('eval',[body,{'state':s},self.d]),direct)
    def test_atomic_local_state_and_outbox(self):
        with tempfile.TemporaryDirectory() as d:
            path=str(Path(d)/'state.db')
            db=sqlite3.connect(path)
            db.executescript('CREATE TABLE state(n INTEGER); INSERT INTO state VALUES(0);'
                             'CREATE TABLE outbox(id TEXT PRIMARY KEY, sent INTEGER);')
            db.execute('BEGIN')
            db.execute('UPDATE state SET n=1')
            db.execute("INSERT INTO outbox VALUES ('e1',0)")
            db.close()  # Uncommitted transaction is discarded.
            db=sqlite3.connect(path)
            self.assertEqual(db.execute('SELECT n FROM state').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT count(*) FROM outbox').fetchone()[0],0)
            with db:
                db.execute('UPDATE state SET n=1')
                db.execute("INSERT INTO outbox VALUES ('e1',0)")
            effects=[]
            effects.append(db.execute('SELECT id FROM outbox WHERE sent=0').fetchone()[0])
            db.close()  # Simulated loss after delivery and before marking sent.
            db=sqlite3.connect(path)
            effects.append(db.execute('SELECT id FROM outbox WHERE sent=0').fetchone()[0])
            self.assertEqual(effects,['e1','e1'])
            db.close()
    def test_idempotent_receiver(self):
        db=sqlite3.connect(':memory:')
        db.execute('CREATE TABLE received(id TEXT PRIMARY KEY)')
        for _ in range(2):
            with db: db.execute('INSERT OR IGNORE INTO received VALUES (?)',('e1',))
        self.assertEqual(db.execute('SELECT count(*) FROM received').fetchone()[0],1)
        db.close()

if __name__=='__main__': unittest.main(verbosity=2)
