from phase21.render import OUT,FAST,MEDIA,BASE,ff,save,read,build,verify
from phase2.audio import effects
from phase2.release import prepare_catalogue


def track(tag,begin,end):
    path=OUT/tag
    audio=path/'sound.m4a'
    if audio.exists():return audio
    if not (BASE/'out2/atlas/index.json').exists():prepare_catalogue()
    save(path/'verified.json',dict(spec=[2,begin,end]))
    wav=path/'sound.wav'
    effects([tag],wav,OUT)
    tmp=path/'sound.tmp.m4a'
    ff('-i',wav,'-c:a','aac','-ar','48000','-b:a','128k',tmp)
    tmp.replace(audio)
    wav.unlink()
    return audio


def mux(image,sound,name):
    tmp=MEDIA/(name+'.tmp.mp4')
    ff('-i',image,'-i',sound,'-map','0:v','-map','1:a','-c','copy','-movflags','+faststart',tmp)
    tmp.replace(MEDIA/(name+'.mp4'))


def ending():
    if (MEDIA/'ending.mp4').exists():return
    m=read(FAST/'result.json')
    n=len(m['actions'])
    a,b=n-20*60,n+8*60
    path=OUT/'tail'
    path.mkdir(exist_ok=True)
    (path/'draw.txt').write_text(f'2 {a} {b} {n-1} {n+300}')
    (path/'encoder.txt').write_text('cpu')
    verify(m,exe=build(True,True,post=True),trace_dir=path,seconds=0)
    mux(path/'raw.mp4',track('tail',a,b),'ending')


if __name__=='__main__':
    ending()
    print('ending exported')
    print(track('check2',0,len(read(FAST/'result.json')['actions'])))
