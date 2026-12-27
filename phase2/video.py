"""Replay real engine frames, using only the Open Cadet effects from data/."""
import os
import shutil
import subprocess as sp
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from runner import BASE, read, save
from phase2.native import OUT, BUILD, build, verify
from phase2.progress import ROOT, VIDEO

FF=BUILD/'phase2-ffmpeg.exe'
MEDIA=OUT/'media'


def ff(*args):
    sp.run([FF,'-loglevel','error','-y',*args],check=True,creationflags=sp.CREATE_NO_WINDOW)


def prepare_video():
    if not FF.exists():
        directory=BUILD/'video'
        encoders=list(directory.glob('imageio_ffmpeg/binaries/*.exe'))
        if not encoders:
            sp.run([sys.executable,'-m','pip','install','--target',directory,'--no-deps',
                    'imageio-ffmpeg==0.6.0'],check=True)
            encoders=list(directory.glob('imageio_ffmpeg/binaries/*.exe'))
        shutil.copyfile(encoders[0],FF)
    MEDIA.mkdir(exist_ok=True)
    return build(True)


def render(exe,tag,model,start=0,stop=None,correct=True,shots=(),cpu=False):
    end=len(model['actions']) if stop is None else stop
    if not 0<=start<=end<=len(model['actions']):
        raise ValueError(tag)
    folder=OUT/'trace'/tag
    folder.mkdir(exist_ok=True,parents=True)
    output=MEDIA/(tag+'-silent.mp4')
    spec=[int(correct),start,end,*shots]
    text=' '.join(map(str,spec))
    if (folder/'verified.json').exists() and (end==start or output.exists()):
        saved=read(folder/'verified.json')
        if saved['spec']==spec and saved['row']==model['replay']:
            return folder
        raise ValueError(f'Output already reserved for another replay: {tag}')
    (folder/'draw.txt').write_text(text)
    (folder/'frames.done').write_text('0')
    for preset in (['cpu'] if cpu else ['gpu','cpu']):
        (folder/'encoder.txt').write_text(preset)
        try:
            verify(model,exe=exe,trace_dir=folder)
            break
        except RuntimeError as e:
            if preset=='cpu' or 'replay mismatch' in str(e):raise
            print('GPU capture failed, retrying in software',e,flush=True)
    if end>start:
        (folder/'raw.mp4').replace(output)
    save(folder/'verified.json',dict(spec=spec,row=model['replay']))
    print('VERIFIED',tag,model['replay']['score'],flush=True)
    return folder


def encode(jobs,parallel=1):
    exe=prepare_video()
    lengths={j[0]:(j[3] if len(j)>3 and j[3] is not None else len(j[1]['actions']))-(j[2] if len(j)>2 else 0) for j in jobs}
    total=sum(lengths.values())
    start=time.time()
    def progress(status,count,label):
        save(VIDEO,dict(pid=os.getpid(),status=status,done=count,total=total,task=label,updated=time.time(),start=start))
    with ThreadPoolExecutor(parallel) as pool:
        work={pool.submit(render,exe,*j):j[0] for j in jobs}
        try:
            while True:
                done=0
                current=[]
                for job,tag in work.items():
                    if job.done():
                        job.result()
                        done+=lengths[tag]
                    else:
                        path=OUT/'trace'/tag/'frames.done'
                        try:part=int(path.read_text())
                        except (OSError,ValueError):part=0
                        done+=min(lengths[tag],part)
                        if job.running():current.append(tag)
                if done==total and all(j.done() for j in work):
                    progress('complete',done,'映像出力')
                    return
                progress('rendering',done,'映像出力   '+' / '.join(current))
                time.sleep(1)
        except BaseException:
            progress('error',done,'映像出力')
            raise


def full_jobs():
    return [('F2',read(ROOT/'F2/record.json'),0,None,True,[600,4500,12000,215999]),
            ('F1',read(ROOT/'F1/record.json'),0,None,True,[600,4500,12000]),
            ('F0',read(BASE/'highlights/best.json'),0,None,True,[250,1600,30000,56773])]


if __name__=='__main__':
    encode(full_jobs())
