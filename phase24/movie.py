"""Render the requested unique games in Phase 2.3 style 5 with game effects only."""
import gzip
import json
import msvcrt
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from runner import BASE,read,save
from phase2.native import build,verify
from phase2.video import FF,ff,prepare_video
from phase23.render import sha
from phase24.status import OUT


def inspect(path,n):
    packages=BASE/'build/avpkg'
    sys.path.insert(0,str(packages))
    try:
        import av
    except ModuleNotFoundError:
        subprocess.run([sys.executable,'-m','pip','install','--target',packages,
                        '--only-binary=:all:','av==16.1.0'],check=True)
        import av
    with av.open(str(path)) as f:
        video,=f.streams.video
        audio,=f.streams.audio
        if ((video.width,video.height,video.average_rate,video.frames,video.codec_context.name)!=(1920,1080,60,n,'h264')
                or audio.codec_context.name!='aac' or abs(audio.duration*audio.time_base-n/60)>.06):
            raise ValueError(f'Bad streams {path} {video.frames}/{n}')
        if not any(frame.to_ndarray().any() for frame in f.decode(audio=0)):
            raise ValueError('Silent effects track')


def part(exe,m,folder,a,b):
    folder.mkdir(parents=True,exist_ok=True)
    spec=dict(spec=[5,a,b],row=m['replay'])
    ok=folder/'part.json'
    if ok.exists():
        if read(ok)!=spec or not (folder/'raw.mp4').exists():raise ValueError(folder)
        return
    (folder/'draw.txt').write_text(f'5 {a} {b}')
    (folder/'frames.done').write_text('0')
    for codec in ['gpu','cpu']:
        (folder/'encoder.txt').write_text(codec)
        try:
            verify(m,exe=exe,seconds=0,trace_dir=folder)
            break
        except RuntimeError as err:
            if codec=='cpu' or 'replay mismatch' in str(err):raise
    save(ok,spec)


def full(exe,m,root,output,update):
    from phase2.audio import effects
    n=len(m['actions'])
    seed=m['replay']['seed']
    if output.exists():
        inspect(output,n)
        return
    third=(n//180)*60
    bounds=[0,third,2*third,n] if third else [0,n]
    ranges=list(zip(bounds,bounds[1:]))
    dirs=[root/f'part{i}' for i in range(len(ranges))]
    with ThreadPoolExecutor(3) as pool:
        jobs=[pool.submit(part,exe,m,d,a,b) for d,(a,b) in zip(dirs,ranges)]
        while True:
            count=0
            for j,d,(a,b) in zip(jobs,dirs,ranges):
                if j.done():
                    j.result()
                    count+=b-a
                else:
                    try:count+=int((d/'frames.done').read_text())
                    except (OSError,ValueError):pass
            update(f'全編を出力中　seed {seed}　{count:,} / {n:,} フレーム　{count/n:.2%}')
            if all(j.done() for j in jobs):
                for j in jobs:j.result()
                break
            time.sleep(1)
    update(f'映像と効果音の結合・検査　seed {seed}')
    for name in ['events.tsv','frames.tsv']:
        if len({sha(d/name) for d in dirs})!=1:raise ValueError(name)
    # Each part records events for the full match, including time outside its frame range.
    save(dirs[0]/'verified.json',dict(spec=[5,0,n]))
    wav=root/'effects.wav'
    effects([dirs[0].name],wav,root)
    manifest=root/'parts.txt'
    manifest.write_text(''.join(f"file '{d.name}/raw.mp4'\n" for d in dirs),encoding='ascii')
    tmp=output.with_suffix('.tmp.mp4')
    ff('-f','concat','-i',manifest,'-i',wav,'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac',
       '-ar','48000','-b:a','160k','-movflags','+faststart',tmp)
    inspect(tmp,n)
    tmp.replace(output)
    wav.unlink()


def moment(source,output,tick,n):
    frame=(tick-1)//2
    a,b=max(0,frame-600),min(n,frame+601)
    if not output.exists():
        tmp=output.with_suffix('.tmp.mp4')
        ff('-ss',f'{a/60:.9f}','-i',source,'-t',f'{(b-a)/60:.9f}','-c:v','libx264','-crf','15',
           '-preset','veryfast','-c:a','aac','-b:a','160k','-movflags','+faststart',tmp)
        inspect(tmp,b-a)
        tmp.replace(output)
    inspect(output,b-a)
    return b-a


def export(summary,update):
    # An early first-hit export and final reporting can overlap.
    with (OUT/'render.lock').open('a+b') as lock:
        while True:
            try:
                msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
                break
            except PermissionError:
                update('初突破試合の全編を出力中')
                time.sleep(2)
        return render(summary,update)


def render(summary,update):
    if not FF.exists():prepare_video()
    if not (BASE/'out2/atlas/index.json').exists():
        from phase2.release import prepare_catalogue
        prepare_catalogue()
    if not (BASE/'out23/aligned.pack').exists():
        from phase23.render import produce
        produce()
    exe=build(True,True,audit=True,alignment=True)
    media=OUT/'media'
    media.mkdir(exist_ok=True)
    first=summary['first_hit']
    best=summary['best']['seed']
    movies=[]
    def add(path,title,n):
        movies.append(dict(file=path.name,title=title,frames=n,sha256=sha(path)))
    for seed in dict.fromkeys([first['seed'],best]):
        data=(OUT/'records'/f'seed-{seed}.json.gz').read_bytes()
        m=json.loads(gzip.decompress(data))
        n=len(m['actions'])
        video=media/f'full-{seed}.mp4'
        full(exe,m,OUT/'render'/str(seed),video,update)
        if seed==first['seed']:
            clip=media/f'first-crossing-{seed}.mp4'
            length=moment(video,clip,first['crossing_tick'],n)
            add(clip,'1億点 初突破の瞬間',length)
        label=('初突破・最高記録' if first['seed']==best else '最高記録' if seed==best else '初突破')
        add(video,f'{label} 全編　seed {seed}',n)
    return movies
