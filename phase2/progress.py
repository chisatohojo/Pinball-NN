"""Progress reporting for the dashboard. No simulation work on the UI thread."""
import ctypes as ct
import mmap
import os
import struct
import subprocess
import sys
import time
from datetime import datetime, timezone, timedelta
from functools import lru_cache
from pathlib import Path

from runner import BASE, read, save

OUT=BASE/'out2'
ROOT=OUT/'experiment'
JST=timezone(timedelta(hours=9))
KEYS=[(r,m) for m in ('cem8','cem16','cem32','ga8') for r in ('F1','F2')]
LIVE=OUT/'live.json'
VIDEO=OUT/'video.json'
_last=0
_counts=None
_counter_tag='Local\\PinballNN_' + str(abs(sum((i+1)*ord(ch) for i,ch in enumerate(str(BASE)))))


def notify(status,task='',done=0,total=128,workers=24,force=False):
    global _last,_counts
    # One aligned word per completed game. Avoid 102,400 sync writes to disk.
    if _counts is None:
        _counts=mmap.mmap(-1, 8, tagname=_counter_tag)
    struct.pack_into('<II',_counts,0,os.getpid(),done)
    now=time.time()
    if not force and done<total and now-_last<1:
        return
    _last=now
    save(LIVE,dict(pid=os.getpid(),status=status,task=task,done=done,total=total,
                   workers=workers,updated=now))


def launch():
    python=Path(sys.executable).with_name('pythonw.exe')
    subprocess.Popen([python if python.exists() else sys.executable,BASE/'monitor.py','--phase2'],
                     cwd=BASE,creationflags=subprocess.CREATE_NO_WINDOW)


def get(p):
    try:
        return read(p)
    except (ValueError,OSError):
        return {}


@lru_cache(maxsize=900)
def metric(path):
    return read(path)


def locked():
    import msvcrt
    try:
        with (ROOT/'training.lock').open('r+b') as f:
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            return False
    except FileNotFoundError:
        return False
    except OSError:
        return True


def alive(pid):
    k=ct.windll.kernel32
    k.OpenProcess.restype=ct.c_void_p
    h=k.OpenProcess(0x100000,0,pid)
    if not h:
        return False
    ret=k.WaitForSingleObject(ct.c_void_p(h),0)
    k.CloseHandle(ct.c_void_p(h))
    return ret==258


class System:
    def __init__(self):
        self.last=(0,0)
    def read(self):
        k=ct.windll.kernel32
        a,b,c=(ct.c_uint64() for _ in range(3))
        k.GetSystemTimes(ct.byref(a),ct.byref(b),ct.byref(c))
        total=b.value+c.value
        cpu=100*(1-(a.value-self.last[0])/max(1,total-self.last[1]))
        self.last=(a.value,total)
        v=(ct.c_uint64*8)()
        v[0]=64
        k.GlobalMemoryStatusEx(ct.byref(v))
        return f'CPU {cpu:.1f}%     メモリ {(v[1]-v[2])/2**30:.1f} / {v[1]/2**30:.1f} GB'


def snapshot():
    live=get(LIVE)
    video=get(VIDEO)
    run=locked()
    if run and live:
        with mmap.mmap(-1,8,tagname=_counter_tag) as counters:
            pid,done=struct.unpack_from('<II',counters)
            if pid==live['pid']:
                live['done']=done
    complete=get(ROOT/'completed.json')
    parts={}
    eval_done=0
    for r in ('F0','F1','F2'):
        for m in ('cem8','cem16','cem32','ga8'):
            d=ROOT/r/m
            stages=['before'] if r=='F0' else ['before','after50','after100']
            for stage in stages:
                folder=d/stage
                if (folder/'summary.json').exists():
                    eval_done+=11 if stage=='before' else 10
                elif folder.exists():
                    eval_done+=len(list(folder.glob('[0-9]*.json')))
            if r=='F0':continue
            state=get(d/'state.json')
            g=state.get('generation',0)
            rows=[metric(d/'trials'/f'{i:04}'/'metrics.json') for i in range(1,g+1)]
            parts[r,m]=dict(g=g,done=g*128,peak=state.get('maximum',0),elapsed=state.get('elapsed',0),
                            avg=sum(x['avg'] for x in rows)/max(1,g),wins=sum(x['wins'] for x in rows),
                            series=[x['best'] for x in rows])
    count=sum(p['done'] for p in parts.values())
    avg=sum(p['done']*p['avg'] for p in parts.values())/max(1,count)
    elapsed=sum(p['elapsed'] for p in parts.values())
    speed=count/max(.01,elapsed)
    status=live.get('status','')
    if complete:
        status='complete'
    elif run and status in ('running','evaluating','resuming') and time.time()-live.get('updated',time.time())>120:
        status='stalled'
    elif not run and status not in ('paused','interrupted','error'):
        status='error' if count or live else 'waiting'
    elif run and not status:status='running'
    if video.get('status')=='rendering' and not alive(video['pid']):
        video['status']='error'
    task=live.get('task','')
    current=128 if count==102400 else 0
    estimate=False
    if run and count<102400 and status=='running':
        key=min(KEYS,key=lambda k:parts[k]['g'])
        p=parts[key]
        gen=p['g']+1
        label=f'{key[0]} {key[1]} 第{gen}世代'
        if task==label:
            current=live['done']
        elif not task:task='モデル評価'
        p['done']+=current
    count+=current if count<102400 else 0
    if video.get('status')=='rendering' and not run:task=video['task']
    if not task or (complete and video.get('status')!='rendering'): task='正式学習・評価完了' if complete else '開始待ち'
    return dict(parts=parts,status=status,task=task,count=count,avg=avg,elapsed=elapsed,
                speed=speed,workers=live.get('workers',complete.get('workers',24)),eval=eval_done,
                current=current,estimate=estimate,video=video)
