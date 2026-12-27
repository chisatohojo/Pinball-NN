import csv
import gzip
import hashlib
import json
import unittest

from runner import BASE, read


class GraphicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root=BASE/'phase22/results'
        with (root/'objects.csv').open(encoding='utf-8-sig') as f:
            cls.rows=list(csv.DictReader(f))
        cls.audit=read(root/'audit.json')

    def test_static_maps(self):
        self.assertEqual(len({r['id'] for r in self.rows}),318)
        self.assertEqual(sum(r['z']=='4096' for r in self.rows),299)
        self.assertFalse(any(int(r['mask_errors']) for r in self.rows))
        self.assertEqual([int(r['id']) for r in self.rows if int(r['clipped_416'])],list(range(473,481)))
        for r in self.rows:
            if int(r['id'])>=115:
                for axis,offset in [('x',137),('y',2)]:
                    self.assertEqual(int(r['dat_'+axis])-offset,int(r['table_'+axis]))

    def test_mounted_parts(self):
        mounts=self.audit['mounts']
        self.assertEqual(sum(r['pixels'] for r in mounts),1141)
        self.assertEqual(len(mounts),7)
        for r in mounts:
            self.assertEqual(len(r['exposedBefore']),8)
            self.assertEqual(r['exposedAfter'],0)
        for r in self.rows:
            if r['name'].startswith(('a_bump','a_flip')):
                for a,k in [('x','width'),('y','height')]:
                    delta=float(r['projected_'+a])-int(r['table_'+a])
                    self.assertTrue(0<=delta<float(r[k]),r)

    def test_replay(self):
        self.assertEqual(self.audit['frames_sha256'],read(BASE/'phase21/results/summary.json')['frames_sha256'])
        self.assertEqual(self.audit['frames'],233300)
        self.assertEqual(self.audit['observed'],sum(bool(r['frames']) for r in self.rows))
        self.assertEqual(self.audit['floor_overlap'],37183)
        for r in self.rows:
            if r['frames'] and r['type']!='ball':
                self.assertEqual([r[k] for k in ('wrong_position','wrong_size','wrong_depth')],['0']*3,r)

    def test_probe(self):
        probe=(BASE/'phase22/studio.lut').read_bytes()
        self.assertEqual(hashlib.sha256(probe).hexdigest(),
                         '82b9910dcd4e44a35afe68b512ca0a002c200388e7b2707e927e0193c78a0d84')

    def test_marked_lenses(self):
        lights={r['id']:r['repairs'] for r in self.audit['lamp_repairs']}
        self.assertEqual(set(lights),set(range(255,261))|set(range(152,161))|set(range(196,214)))
        self.assertEqual(sum(n for i,n in lights.items() if i>=255),21)
        self.assertEqual(sum(n for i,n in lights.items() if i<255),85)

    def test_frozen_network_on_new_seed(self):
        result=BASE/'phase22/results'
        summary=read(result/'seeds.json')
        def load(path):
            return json.loads(gzip.decompress(path.read_bytes()))
        old=load(BASE/'phase21/results/replay.json.gz')
        alt=load(result/'seed-207202.json.gz')
        for k in ('weights','method','hidden','generation','rule','member'):
            self.assertEqual(old[k],alt[k])
        self.assertEqual(alt['replay'],summary['best'])
        self.assertEqual(alt['replay']['seed'],207202)
        self.assertEqual(alt['replay']['seconds'],0)
        self.assertTrue(alt['replay']['ended'])
        self.assertEqual(summary['last']-summary['first']+1,summary['count'])
        for k in ('requested','actions'):
            self.assertEqual(len(alt[k]),(alt['replay']['ticks']+1)//2)
