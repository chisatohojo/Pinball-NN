"""Render consecutive frame ranges. Every worker replays the same complete match."""
import os
import time
from concurrent.futures import ThreadPoolExecutor
from runner import BASE,read,save
from phase2.native import build,verify
from phase2.video import FF,prepare_video,ff

OUT=BASE/'out21'
FAST=OUT/'fast'
MEDIA=OUT/'media'
STATE=OUT/'progress.json'


def status(stage,task,start,**values):
    save(STATE,dict(pid=os.getpid(),stage=stage,task=task,start=start,now=time.time(),**values))


def part(exe,model,num,a,b):
    folder=OUT/f'part{num}'
    folder.mkdir(exist_ok=True)
    spec=dict(row=model['replay'],first=a,stop=b)
    done=folder/'ok.json'
    if done.exists():
        if read(done)!=spec or not (folder/'raw.mp4').exists():raise ValueError(folder)
        return
    (folder/'draw.txt').write_text(f'2 {a} {b} {b-1}')
    (folder/'frames.done').write_text('0')
    for preset in ['gpu','cpu']:
        (folder/'encoder.txt').write_text(preset)
        try:
            verify(model,exe=exe,seconds=0,trace_dir=folder)
            break
        except RuntimeError as err:
            if preset=='cpu' or 'replay mismatch' in str(err):raise
            print('Switching to software',err,flush=True)
    save(done,spec)


def encode():
    model=read(FAST/'result.json')
    n=len(model['actions'])
    MEDIA.mkdir(exist_ok=True)
    start=time.time()
    status('render','全編の描画を準備中',start,total=n,done=0)
    if not FF.exists():prepare_video()
    exe=build(True,True)
    cut=(n//180)*60
    bounds=[0,cut,2*cut,n]
    with ThreadPoolExecutor(3) as pool:
        jobs=[pool.submit(part,exe,model,i,a,b) for i,(a,b) in enumerate(zip(bounds,bounds[1:]))]
        counts=[0]*3
        while True:
            for i,j in enumerate(jobs):
                if j.done():
                    j.result()
                    counts[i]=bounds[i+1]-bounds[i]
                else:
                    try:counts[i]=int((OUT/f'part{i}/frames.done').read_text())
                    except (ValueError,OSError):pass
            status('render','ノーカット映像の書き出し',start,total=n,done=sum(counts))
            if all(j.done() for j in jobs):
                for j in jobs:j.result()
                break
            time.sleep(1)
    status('assemble','映像の結合と照合',start,total=n,done=n)
    manifest=OUT/'parts.txt'
    manifest.write_text(''.join(f"file 'part{i}/raw.mp4'\n" for i in range(3)),encoding='ascii')
    ff('-f','concat','-i',manifest,'-c:v','copy','-an',OUT/'picture.mp4')
    print('VIDEO',n,flush=True)


if __name__=='__main__':
    encode()
