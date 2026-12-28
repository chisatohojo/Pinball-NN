import gzip
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from phase24 import finish,run,status
from phase24.preview import publish
from phase23.render import sha
from runner import read


def fake(seed,score,ticks=120):
    row=dict.fromkeys(run.KEYS,0)
    row.update(seed=seed,score=score,ended=1,shots=1,moving=44,ticks=ticks)
    return row,b'F'*((ticks+1)//2)


class MillionTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.model=run.frozen()
        run.initialize(self.db,self.model)

    def test_model(self):
        self.assertEqual((self.model['hidden'],len(self.model['weights'])),(32,257))
        self.assertEqual((status.FIRST,status.END,status.COUNT,status.WORKERS),(310000,1310000,1000000,24))
        self.assertNotIn('actions',self.model)

    def test_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            flag=Path(tmp)/'pause'
            state=Path(tmp)/'state.json'
            def play(rule,w,seed,exe,seconds):
                self.assertEqual((rule,w,seconds),('F2',self.model['weights'],0))
                if seed==run.FIRST:flag.touch()
                return fake(seed,seed)
            with patch.multiple(run,STATE=state,PAUSE=flag,play=play,WORKERS=1,COUNT=4,END=run.FIRST+4):
                self.assertEqual(run.simulate(self.db,self.model,None)['stage'],'paused')
                self.assertEqual(read(state)['done'],1)
                flag.unlink()
                result=run.simulate(self.db,self.model,None)
                self.assertEqual(result['lanes'],[4])
                self.assertEqual(run.simulate(self.db,self.model,None)['elapsed'],result['elapsed'])
                self.assertEqual(self.db.execute('select count(*) from games').fetchone()[0],4)

    def test_incomplete_or_duplicate(self):
        with self.assertRaises(ValueError):finish.stats(self.db)
        row,t=fake(run.FIRST+24,10)
        run.record(self.db,self.model,row,t,None)
        with self.assertRaises(ValueError):run.restore(self.db)
        with self.assertRaises(sqlite3.IntegrityError):run.record(self.db,self.model,row,t,None)
        with self.assertRaises(ValueError):run.record(self.db,self.model,dict(row,ended=0),t,None)

    def test_records(self):
        best=None
        for i,points in enumerate([100,101000000,100000000,500]):
            r,t=fake(run.FIRST+i,points,121)
            best=run.record(self.db,self.model,r,t,best)
        with patch.multiple(finish,COUNT=4,END=run.FIRST+4):
            s,wanted=finish.stats(self.db)
            self.assertEqual([r['seq'] for r in wanted],[1,2,3])
            self.assertEqual((s['hits'],s['median'],s['median_seconds']),(2,50000250,121/120))
            self.assertAlmostEqual(s['mean_points_minute'],s['mean']*7200/121,delta=1e-5)
            self.db.execute('DELETE FROM records WHERE seed=?',(run.FIRST+2,))
            with self.assertRaises(ValueError):finish.stats(self.db)

    def test_no_movie_report(self):
        row,t=fake(run.FIRST,600000)
        run.record(self.db,self.model,row,t,None)
        with patch.multiple(finish,COUNT=1,END=run.FIRST+1):
            s,_=finish.stats(self.db)
        s.update(elapsed=2,finished=123456,verified=[],first_hit=None,movies=[])
        with tempfile.TemporaryDirectory() as tmp:
            publish(s,Path(tmp))
            html=(Path(tmp)/'index.html').read_text(encoding='utf8')
            self.assertIn('600,000',html)
            self.assertNotIn('<video',html)
            self.assertIn('counts=[1]',html)

    def test_dashboard(self):
        d=dict(stage='running',updated=100,elapsed=90,pid=os.getpid(),done=10000)
        self.assertEqual(status.metrics(d,110),('running',10000,100,100,9900))
        self.assertIsNone(status.metrics(dict(d,stage='paused'),110)[-1])

    @unittest.skipUnless((status.REPORT/'summary.json').exists(),'Archive not published')
    def test_complete_archive(self):
        s=read(status.REPORT/'summary.json')
        self.assertEqual(s['checks']['seeds'],1000000)
        self.assertEqual(sum(s['distribution']),1000000)
        self.assertEqual(sum(s['distribution'][100:]),s['hits'])
        self.assertEqual(s['checks']['invalid'],0)
        self.assertEqual(s['best']['score'],max(r['score'] for r in s['verified']))
        self.assertEqual(s['first_hit'],next((r for r in s['verified'] if r['crossing_tick']),None))
        for r in s['verified']:
            path=status.REPORT/'records'/f"seed-{r['seed']}.json.gz"
            self.assertEqual(sha(path),r['sha256'])
            m=json.loads(gzip.decompress(path.read_bytes()))
            self.assertEqual(m['weights'],self.model['weights'])
            self.assertEqual(len(m['actions']),len(m['requested']))
            self.assertEqual(len(m['actions']),r['decisions'])
            self.assertEqual(m['replay']['score'],r['score'])
