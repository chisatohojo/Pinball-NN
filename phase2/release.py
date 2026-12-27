"""Local media production. Phase 1 files are read-only inputs."""
import argparse
import gzip
import json
import os
import subprocess

from runner import BASE, read, save
from phase2.native import OUT, HERE, verify, play, split, build
from phase2.progress import ROOT, VIDEO, alive, get, launch
from phase2.report import RESULT


def archived(rule,kind):
    return json.loads(gzip.decompress((RESULT/f'{rule}-{kind}.json.gz').read_bytes()))


def load_model(rule,kind='record'):
    if rule=='F0':
        return read(BASE/'highlights/best.json')
    path=ROOT/rule/f'{kind}.json'
    return read(path) if path.exists() else archived(rule,kind)


def restore_inputs():
    # Reproduce clips from the small Git archive, even without the 102,400 trials.
    folder=OUT/'archive'
    for rule in ('F1','F2'):
        for name in ('record','first-10m'):
            path=folder/rule/f'{name}.json'
            if not path.exists():
                save(path,archived(rule,name))
    for rule in ['F0','F1','F2']:
        models=[('cem8',1129)]
        if rule=='F1':models.append(('ga8',50010))
        if rule=='F2':models.append(('cem32',50001))
        for method,seed in models:
            for stage in (['before','after100'] if seed>50000 else ['before']):
                path=folder/rule/method/stage/f'{seed}.json'
                if path.exists():continue
                origin=read(HERE/'sources'/f'{method}.json') if stage=='before' else archived(rule,'record')
                row,trace=play(rule,origin['weights'],seed)
                save(path,dict(origin,rule=rule,replay=row,**split(trace)))
    return folder


def prepare_catalogue():
    if not (HERE/'node_modules/@napi-rs/canvas').exists():
        subprocess.run(['npm.cmd','ci','--no-audit','--no-fund'],check=True,cwd=HERE)
    for name in ('extract','audit'):
        subprocess.run(['node',HERE/(name+'.js')],check=True)


def production():
    from phase2 import clips, video, audio, preview
    v=get(VIDEO)
    if v.get('status')=='rendering' and alive(v['pid']):
        raise SystemExit('An export is already running.')
    build()
    if not (ROOT/'completed.json').exists():
        clips.ROOT=video.ROOT=restore_inputs()
    launch()
    prepare_catalogue()
    video.encode(video.full_jobs())
    clips.main()
    for tag in ('F0','F1','F2'):
        audio.mux(tag)
    preview.preview()


def watch(rule):
    # The requested and gated inputs are re-evaluated before playing the movie.
    from phase2.video import MEDIA
    from phase2.audio import mux
    build()
    m=load_model(rule)
    print(verify(m))
    movie=MEDIA/f'{rule}-sfx.mp4'
    if not movie.exists():
        v=get(VIDEO)
        if v.get('status')=='rendering' and alive(v['pid']):
            raise SystemExit('Export in progress. Use progress-monitor.bat to follow it.')
        if not (OUT/'atlas/index.json').exists():prepare_catalogue()
        shots={'F0':[250,1600,30000,56773],'F1':[600,4500,12000],'F2':[600,4500,12000,215999]}
        from phase2.video import encode
        encode([(rule,m,0,None,True,shots[rule])])
        mux(rule)
    os.startfile(movie)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['watch','live','assets','catalogue','preview','verify'])
    parser.add_argument('--rule',choices=['F0','F1','F2'],default='F2')
    args=parser.parse_args()
    if args.command=='watch':watch(args.rule)
    elif args.command=='live':
        print(verify(load_model(args.rule),exe=build(True),watch=True))
    elif args.command=='catalogue':prepare_catalogue()
    elif args.command=='preview':
        if not (OUT/'index.html').exists():production()
        os.startfile(OUT/'index.html')
    elif args.command=='verify':
        build()
        for r in ['F0','F1','F2']:
            print(r,verify(load_model(r)))
    else:production()
