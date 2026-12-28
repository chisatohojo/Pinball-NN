"""Check the delivered MP4 itself against the Phase 2.4 event, ball and frame logs."""
import csv
import subprocess
import numpy as np
from phase25 import BASE,GAME,LOG,ROOT,notify,save,sys,read
from phase2.video import ff,FF
from phase2.audio import effects
from phase23.render import sha
from phase24.movie import inspect

N=331407


def audio():
    ref=ROOT/'effects.wav'
    if not ref.exists():effects([LOG.name],ref,LOG.parent)
    expected=ROOT/'sync.m4a'
    ff('-i',ref,'-c:a','aac','-ar','48000','-b:a','160k',expected)
    def digest(p):
        return subprocess.check_output([FF,'-loglevel','error','-i',p,'-map','0:a','-c','copy','-f','hash','-']).decode().strip()
    if digest(GAME)!=digest(expected):raise ValueError('Different AAC from original event timing')
    return digest(expected)


def scan():
    notify(0,'ゲーム内の効果音ログから音声を照合中',0,N)
    inspect(GAME,N)
    import av
    if sha(GAME)!=read(BASE/'phase24/results/summary.json')['movies'][1]['sha256']:raise ValueError(GAME)
    aac=audio()
    objects=list(csv.DictReader((LOG/'positions.csv').open()))
    wrong=[r for r in objects if int(r['id'])>=115 and any(int(r[k]) for k in ('wrong_position','wrong_size','wrong_depth'))]
    if wrong:raise ValueError(wrong[:3])
    balls={}
    with (LOG/'balls.csv').open() as f:
        for row in csv.reader(f):
            if row[0]=='tick':continue
            tick,id,x,y,group,overlap=map(int,[*row[:4],*row[-2:]])
            x=round(270+(x+(id-99)//2)*1378/600)
            y=round((y+(id-99)//2)*1080/470)
            balls[(tick-1)//2]=(x,y,group,overlap)
    peak=np.zeros(N,dtype=np.int16)-1
    change=np.zeros(N,dtype=np.float32)
    seq=0
    with av.open(str(GAME)) as c, (LOG/'frames.tsv').open('rb') as f:
        a=c.streams.audio[0]
        v=c.streams.video[0]
        v.thread_type='AUTO'
        prev=None
        for i,frame in enumerate(c.decode(video=0)):
            if frame.pts*v.time_base*60!=i:raise ValueError(('timing',i))
            line=f.readline().split(b'\t',2)
            if int(line[0])!=min(2*(i+1),662813):raise ValueError(('tick',i))
            if not seq and int(line[1])>=100000000:seq=i
            p=frame.planes[0]
            y=np.frombuffer(p,dtype=np.uint8,count=p.line_size*1080).reshape(1080,-1)
            small=y[20:966:7,277:1106:7].astype(np.int16)
            if prev is not None:change[i]=np.abs(small-prev).mean()
            prev=small
            if i in balls:
                x0,y0,g,ol=balls[i]
                if 10<x0<1900 and 10<y0<1070:peak[i]=y[y0-9:y0+10,x0-9:x0+10].max()
            if i%900==0:notify(0,f'映像と銀玉を検査中　{i:,} / {N:,} フレーム',i,N)
        if i+1!=N or f.readline() or seq!=319367:raise ValueError((i,seq))
    audio_samples=0
    with av.open(str(GAME)) as c:
        for a in c.decode(audio=0):
            if a.pts*a.time_base*48000!=audio_samples:raise ValueError('audio timestamp gap')
            audio_samples+=a.samples
    if abs(audio_samples-800*N)>1024:raise ValueError('audio tail')
    np.savez(ROOT/'scan.npz',peak=peak,change=change)
    data=dict(frames=N,first_crossing=seq,audio_samples=audio_samples,aac=aac,objects=len(objects)-len([r for r in objects if int(r['id'])<115]),
              ball_frames=len(balls),overlaps=sum(q[3] for q in balls.values()),low=int(((peak>=0)&(peak<145)).sum()))
    save(ROOT/'qc.json',data)
    print(data)
    notify(0,'映像・音声の時刻照合が終了しました',N,N)


if __name__=='__main__':scan()
