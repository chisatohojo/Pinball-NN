"""Re-render saved games with the aligned Phase 2.3 renderer and the original sound events."""
from concurrent.futures import ThreadPoolExecutor
from phase25 import BASE,ROOT,MEDIA,read,save,notify,time
from phase2.audio import effects
from phase2.native import build
from phase2.video import ff
from phase23.archive import winner
import json
import gzip
from phase24.movie import part,inspect

NAMES=['01_idle','02_early','03_middle','04_late','05_F0','06_F1','07_F2','09_first10M','10_record65M','11_record85M']
TITLE=['未学習・自動発射のみ','学習初期・第1世代時点','学習中期・第50世代時点','学習後期・第100世代時点',
       'F0・追加制限なし','F1・120 ms','F2・完全復帰','初の1,000万点','65,708,500点','85,213,000点']


def sources():
    row=next(r for r in read(BASE/'runs/baseline/summary.json')['idle']['rows'] if r['seed']==50001)
    zero='0'*((row['ticks']+1)//2)
    idle=dict(weights=[0.]*65,actions=zero,requested=zero,replay=row)
    stages=[read(BASE/f'runs/comparison/cem32-{i:04}/50001.json') for i in [1,50,100]]
    gates=[read(BASE/f'out2/experiment/F{i}/cem32/before/50001.json') for i in range(3)]
    if not all(m['weights']==stages[-1]['weights'] for m in gates):raise ValueError('weights')
    records=[read(BASE/'highlights/first-10m.json'),read(BASE/'out21/fast/result.json'),winner()]
    clips=[]
    for i,m in enumerate([idle,*stages,*gates,*records]):
        r=m['replay']
        n=len(m['actions'])
        if not r['ended'] or (r['ticks']+1)//2!=n:raise ValueError(r)
        # The video build accepts only unlimited playback. Every original run reached game over.
        m=dict(m,replay=dict(r,seconds=0))
        start,stop=(0,3600) if i<7 else (n-3600,n+240)
        if i<7 and n<stop:raise ValueError('short source')
        clips.append((NAMES[i],m,start,stop,i>=7))
    best=json.loads(gzip.decompress((BASE/'phase24/results/records/seed-928940.json.gz').read_bytes()))
    n=len(best['actions'])
    clips.append(('14_ending',best,n-1200,n+240,True))
    return clips


def render(job,exe):
    tag,m,a,b,post=job
    d=ROOT/tag
    out=MEDIA/(tag+'.mp4')
    if not out.exists():
        part(exe,m,d,a,b)
        save(d/'verified.json',dict(spec=[5,a,b],row=m['replay']))
        wav=d/'events.wav'
        effects([tag],wav,ROOT)
        tmp=d/'mix.mp4'
        ff('-i',d/'raw.mp4','-i',wav,'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac',
           '-ar','48000','-b:a','160k','-movflags','+faststart',tmp)
        inspect(tmp,b-a)
        tmp.replace(out)
    print(tag,m['replay']['score'],flush=True)


def run():
    MEDIA.mkdir(exist_ok=True,parents=True)
    jobs=sources()
    total=sum(b-a for _,_,a,b,_ in jobs)
    notify(1,'補正済み描画の準備中',0,total)
    exes={post:build(True,True,post=post,audit=True,alignment=True) for post in [False,True]}
    with ThreadPoolExecutor(3) as pool:
        futures=[pool.submit(render,j,exes[j[-1]]) for j in jobs]
        while True:
            done=0
            active=[]
            for (tag,_,a,b,_),j in zip(jobs,futures):
                if j.done():
                    j.result()
                    done+=b-a
                elif j.running():
                    active.append(tag)
                    try:done+=min(b-a,int((ROOT/tag/'frames.done').read_text()))
                    except (OSError,ValueError):pass
            notify(1,'映像と効果音　'+' / '.join(active),done,total)
            if all(j.done() for j in futures):
                for j in futures:j.result()
                break
            time.sleep(1)
    notify(1,'記録映像の書き出し完了',total,total)


if __name__=='__main__':run()
