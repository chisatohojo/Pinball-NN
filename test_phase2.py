import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from runner import BASE, read, save
from phase2 import native,progress
from phase2.experiment import stats
from phase2.release import archived


class Phase2Tests(unittest.TestCase):
    @unittest.skipUnless((native.OUT/'trace/F2/frames.tsv').exists(),'Requires F2 export')
    def test_f2_previous_angles(self):
        model=archived('F2','record')
        held=0
        angles=(0.,0.)
        with (native.OUT/'trace/F2/frames.tsv').open(encoding='utf8') as frames:
            for i,line in enumerate(frames):
                _,_,_,req,actual,left,right,_=line.split('\t',7)
                self.assertEqual(req,model['requested'][i])
                accepted=int(req)
                for bit,angle in zip((1,2),angles):
                    if not held&bit and angle!=0:
                        accepted &= ~bit
                self.assertEqual(actual,str(accepted))
                self.assertEqual(actual,model['actions'][i])
                held=accepted
                angles=float(left),float(right)
        self.assertEqual(i+1,len(model['actions']))

    def test_f1_both_sides(self):
        model=archived('F1','record')
        row=model['replay']
        last=[-120,-120]
        held=0
        presses=[0,0]
        refused=[0,0]
        self.assertEqual(len(model['requested']),len(model['actions']))
        for i,(request,action) in enumerate(zip(model['requested'],model['actions'])):
            request=int(request)
            expected=request
            for side,bit in enumerate((1,2)):
                if request&bit and not held&bit:
                    if (2*i-last[side])*1000<120*120:
                        expected &= ~bit
                        refused[side]+=1
                    else:
                        last[side]=2*i
                        presses[side]+=1
            self.assertEqual(expected,int(action))
            held=expected
        self.assertEqual(presses,[row['left'],row['right']])
        self.assertEqual(refused,[row['deny_l'],row['deny_r']])

    def test_input_packing(self):
        packed=bytes(65+i for i in range(16))
        self.assertEqual(native.split(packed),dict(requested='0000111122223333',actions='0123012301230123'))

    @unittest.skipUnless(native.EXE.exists(),'Requires the Windows build')
    def test_f0_exact_and_gated_replays(self):
        old=read(BASE/'highlights/best.json')
        row=native.verify(old)
        self.assertEqual(row['deny_l']+row['deny_r'],0)
        for rule in ['F1','F2']:
            native.verify(archived(rule,'first-10m'))

    @unittest.skipUnless(os.name=='nt','Windows progress transport')
    def test_trial_counter(self):
        with tempfile.TemporaryDirectory() as td:
            test=Path(td)
            with patch.multiple(progress,ROOT=test,LIVE=test/'live.json',VIDEO=test/'video.json',locked=lambda:True):
                progress.notify('running','F1 cem8 第1世代',0,force=True)
                progress.notify('running','F1 cem8 第1世代',37)
                p=progress.snapshot()
                self.assertEqual(p['count'],37)
                self.assertEqual(p['current'],37)
                self.assertEqual(p['parts']['F1','cem8']['done'],37)
                self.assertEqual(p['parts']['F2','cem8']['done'],0)
                self.assertFalse(p['estimate'])

    def test_status_after_exit(self):
        with tempfile.TemporaryDirectory() as td:
            test=Path(td)
            with patch.multiple(progress,ROOT=test,LIVE=test/'live.json',VIDEO=test/'video.json'):
                for state,shown in [('paused','paused'),('interrupted','interrupted'),('running','error')]:
                    save(progress.LIVE,dict(status=state,pid=0))
                    self.assertEqual(progress.snapshot()['status'],shown)
                save(test/'completed.json',dict(games=102400,workers=24))
                self.assertEqual(progress.snapshot()['status'],'complete')


if __name__=='__main__':
    unittest.main()
