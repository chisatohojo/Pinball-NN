"""Mix the shipped CC0 WAV effects against the engine's actual 120 Hz timeline."""
import bisect
import wave
import numpy as np
from runner import BASE,read
from phase2.video import OUT,MEDIA,ff

RATE=22050


def source(folder):
    meta=read(folder/'verified.json')
    start,stop=meta['spec'][1:3]
    with (folder/'events.tsv').open() as f:
        return [(int(tick)*RATE//120-start*RATE//60,int(group))
                for tick,group in (line.split() for line in f)],(stop-start)*RATE//60


def effects(tags,output,trace_root=OUT/'trace'):
    samples={}
    for key,name in read(OUT/'atlas/index.json')['wav'].items():
        path=BASE/'data'/name
        with wave.open(str(path),'rb') as f:
            if f.getparams()[:3]!=(1,2,RATE):raise ValueError(name)
            samples[int(key)]=np.frombuffer(f.readframes(f.getnframes()),'<i2').astype(np.float32)/32768
    sounds=[]
    for tag in tags:
        events,total=source(trace_root/tag)
        sounds.extend(events)
    sounds.sort()
    assert sounds
    with wave.open(str(output),'wb') as f:
        f.setparams((1,2,RATE,0,'NONE','not compressed'))
        # Mix in bounded blocks. Preserve event timing and avoid clipping even on
        # simultaneous bumper hits. Turn down the very frequent flipper clicks.
        tail=max(map(len,samples.values()))
        for base in range(0,total,10*RATE):
            end=min(base+10*RATE,total)
            mix=np.zeros(end-base,dtype=np.float32)
            for j in range(bisect.bisect_left(sounds,(base-tail,)),bisect.bisect_left(sounds,(end,))):
                at,k=sounds[j]
                s=samples[k]
                a=max(at,base)
                b=min(at+len(s),end)
                if b>a:
                    mix[a-base:b-base]+=s[a-at:b-at]*(.30 if k in (60,61) else 1.)
            values=np.tanh(mix*(1.5/len(tags)**.5))
            f.writeframesraw((values*30500).astype('<i2').tobytes())


def mux(name,tags=None):
    video=MEDIA/(name+'-silent.mp4')
    output=MEDIA/(name+'-sfx.mp4')
    if output.exists() and output.stat().st_mtime>=video.stat().st_mtime:
        return
    wav=OUT/'trace'/(name+'.wav')
    effects(tags or [name],wav)
    tmp=output.with_suffix('.tmp.mp4')
    ff('-i',video,'-i',wav,'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-ar','48000',
       '-b:a','128k','-movflags','+faststart',tmp)
    tmp.replace(output)
    wav.unlink()
    print('AUDIO',name,flush=True)


if __name__=='__main__':
    for tag in ('F0','F1','F2'):
        mux(tag)
