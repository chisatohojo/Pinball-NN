import csv
import unittest
from runner import BASE,read

RESULT=BASE/'phase25/results'


def table(name):
    with (RESULT/name).open(encoding='utf-8-sig') as f:return list(csv.reader(f))[1:]


class EditorTests(unittest.TestCase):
    def test_inventory(self):
        rows=table('catalog.csv')
        self.assertEqual(len({r[1] for r in rows}),44)
        self.assertEqual(sum(r[1].startswith('01_video/') for r in rows),14)
        self.assertEqual(sum(r[1].startswith('02_stills/') for r in rows),19)
        self.assertEqual(sum(r[1].startswith('04_shorts/') for r in rows),5)
        self.assertEqual(sum(r[3]=='3840x2160' for r in rows),3)

    def test_markers(self):
        films={r[1]:int(r[4]) for r in table('catalog.csv') if r[4]}
        cues=table('markers.csv')
        self.assertEqual(set(films),{r[0] for r in cues})
        for path,_,time,index,_ in cues:
            self.assertIn(int(index),range(films[path]))
            h,m,s=time.split(':')
            self.assertAlmostEqual(int(index)/60,int(h)*3600+int(m)*60+float(s),delta=.00051)
        self.assertEqual(films['01_video/13_full.mp4'],331407)

    def test_source_timing(self):
        qc=read(RESULT/'qc.json')
        original=read(BASE/'phase24/results/summary.json')
        self.assertEqual(qc['frames'],original['movies'][1]['frames'])
        self.assertEqual(qc['first_crossing'],(original['first_hit']['crossing_tick']-1)//2)
        self.assertLess(abs(qc['audio_samples']-qc['frames']*800),1024)

    def test_occlusion(self):
        m=read(RESULT/'motion.json')
        self.assertEqual(sum(m[k]['frames'] for k in ('sheltered','spinner','drain')),read(RESULT/'qc.json')['low'])
        for key in ('review','visible_still','floor_low'):
            self.assertEqual(m[key]['frames'],0)
