import csv
import gzip
import hashlib
import json
import math
import unittest

from runner import BASE, read

OUT=BASE/'phase23/results'


def table(name):
    with (OUT/(name+'.csv')).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


class RegistrationTests(unittest.TestCase):
    def test_assets(self):
        rows=table('objects')
        self.assertEqual(len({r['id'] for r in rows}),318)
        self.assertEqual(sum(int(r['frames'])>0 for r in rows),280)
        for row in rows:
            self.assertEqual(int(row['alpha_z_errors']),0)
            if int(row['id'])>=115:
                self.assertGreater(int(row['component']),0)
                self.assertEqual(int(row['table_x'])+137,int(row['dat_x']))
                self.assertEqual(int(row['table_y'])+2,int(row['dat_y']))
            if row['relation']=='direct':self.assertGreater(int(row['segments']),0)
        self.assertEqual(sum(r['placement'] in ('indicator','rollover','bumper','fuel','hyperspace') for r in rows),40)

    def test_measured_offsets(self):
        data=read(OUT/'registration.json')
        self.assertGreater(data['minDet'],0)
        self.assertLess(max(p['residual'] for p in data['pins']),1e-6)
        for cup in data['cups']:
            self.assertGreater(math.dist(cup['old'],cup['foot']),4)
            self.assertGreater(cup['foot'][1],cup['contact'][1])
        rows=table('objects')
        windows=[r for r in rows if r['placement']=='hyperspace']
        self.assertEqual(len(windows),4)
        self.assertTrue(all(int(r['outside_window_2x'])==0 for r in windows))
        for row in rows:
            if row['target_x']:
                self.assertLess(float(row['new_distance']),.36)
            if row['placement']=='fuel':
                self.assertEqual(int(row['collider']),int(row['id'])+276)
                self.assertLess(float(row['new_distance']),.05)

    def test_grid_and_camera(self):
        d=read(OUT/'audit.json')
        self.assertEqual(d['registeredEdges'],1229)
        self.assertEqual(d['engineComponents'],343)
        self.assertEqual(d['segments'],len(table('collision')))
        self.assertEqual(d['planes'],len(table('planes')))
        self.assertEqual(sum(d['ball']['counts'].values()),224290)
        self.assertAlmostEqual(d['ballRadius'],.3,places=6)
        self.assertAlmostEqual(d['upperLevel'],1.063,places=3)
        self.assertEqual(d['principalPoint'],[183,238])
        m=d['camera']
        circles={int(r['id']):r for r in table('collision') if r['type']=='circle'}
        for cup in read(OUT/'registration.json')['cups']:
            c=circles[cup['id']]
            self.assertEqual(c['mask'],'4')
            for key,offset in [('foot',0),('contact',d['ballRadius'])]:
                v=[float(c['x']),float(c['y']),d['upperLevel']+offset,1]
                x,y,z=[sum(u*w for u,w in zip(m[i:i+4],v)) for i in (0,4,8)]
                point=(183+m[12]*x/z,238+m[12]*y/z)
                self.assertLess(math.dist(point,cup[key]),.001)

    def test_unchanged_play(self):
        checks=read(OUT/'checks.json')
        self.assertEqual(checks['frames.tsv'],read(BASE/'phase21/results/summary.json')['frames_sha256'])
        self.assertEqual(checks['balls.csv'],read(BASE/'phase22/results/audit.json')['verified']['balls.csv'])

    def test_archive(self):
        d=read(OUT/'challenge.json')
        self.assertEqual((d['first'],d['last'],d['count'],d['workers']),(210000,309999,100000,24))
        self.assertEqual(d['hits'],sum(r['hundred_million'] is not None for r in d['verified']))
        self.assertEqual(d['best']['score'],max(r['score'] for r in d['verified']))
        reference=json.loads(gzip.decompress((BASE/'phase21/results/replay.json.gz').read_bytes()))
        for entry in d['verified']:
            seed=entry['seed']
            b=(OUT/'records'/f'seed-{seed}.json.gz').read_bytes()
            self.assertEqual(hashlib.sha256(b).hexdigest(),entry['sha256'])
            record=json.loads(gzip.decompress(b))
            self.assertTrue(210000<=seed<=309999)
            for k in ('weights','rule','method','hidden','generation','member'):
                self.assertEqual(record[k],reference[k])
            row=record['replay']
            self.assertEqual(row['seed'],seed)
            self.assertEqual(row['score'],entry['score'])
            self.assertEqual(row['seconds'],0)
            self.assertTrue(row['ended'])
            for k in ('requested','actions'):
                self.assertEqual(len(record[k]),(row['ticks']+1)//2)
