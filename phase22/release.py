"""Reproduce the inspection and comparison without modifying any prior run."""
import argparse
import gzip
import hashlib
import json
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from runner import BASE,read,save
from phase2.native import build,verify
from phase2.video import FF,ff,prepare_video
from phase2.audio import effects
from phase2.release import prepare_catalogue
from phase21.trial import RESULT,digest
from phase22.progress import OUT,update,launch,STATE

HERE=BASE/'phase22'
MEDIA=OUT/'media'
REPORT=HERE/'results'
N=233300
SHOTS=[2426,4500,11759,215999,232399,233291,233299,233600]
JOBS={'before':(2,N-1200,N+480),'restore':(3,N-1200,N+480),
      'studio':(4,N-1200,N+480),'ramp':(3,186*60,206*60),'tunnel':(3,38*60,43*60)}
CLIP='seed-207202'
LENGTHS={k:b-a for k,(_,a,b) in JOBS.items()} | {CLIP:1680}
TOTAL=sum(LENGTHS.values())


def model():
    return json.loads(gzip.decompress((RESULT/'replay.json.gz').read_bytes()))


def prepare():
    OUT.mkdir(exist_ok=True)
    if not (BASE/'phase2/node_modules/@napi-rs/canvas').exists() or not (BASE/'out2/atlas/index.json').exists():
        prepare_catalogue()
    subprocess.run(['node',HERE/'bake.js'],check=True,cwd=BASE)


def replay(exe,name,record=None):
    reference=model() if record is None else record
    n=len(reference['actions'])
    style,a,b=JOBS[name] if record is None else (3,max(0,n-1200),n+480)
    folder=OUT/name
    folder.mkdir(exist_ok=True)
    spec=[style,a,b,*(SHOTS if record is None else [n-1])]
    (folder/'draw.txt').write_text(' '.join(map(str,spec)))
    (folder/'frames.done').write_text('0')
    for mode in (['cpu'] if name in ('ramp','tunnel') else ['gpu','cpu']):
        (folder/'encoder.txt').write_text(mode)
        try:
            row=verify(reference,exe=exe,seconds=0,trace_dir=folder)
            break
        except RuntimeError as error:
            if mode=='cpu' or 'replay mismatch' in str(error):raise
    if not row['ended'] or row['score']!=reference['replay']['score']:raise RuntimeError(row)
    save(folder/'verified.json',dict(spec=spec,row=row))
    print(name,row['score'],flush=True)


def check():
    expected=read(RESULT/'summary.json')['frames_sha256']
    hashes={}
    for name in JOBS:
        d=OUT/name
        frames=hashlib.sha256()
        with (d/'frames.tsv').open('rb') as f:
            for _ in range(N):frames.update(f.readline())
            if sum(1 for line in f)!=480:raise ValueError('Tail')
        if frames.hexdigest()!=expected:raise ValueError(name+' simulation changed')
        hashes['frames.tsv']=frames.hexdigest()
        for file in ('events.tsv','positions.csv','balls.csv'):
            value=digest(d/file)
            if hashes.setdefault(file,value)!=value:raise ValueError(file)
    return hashes


def video(name):
    src=OUT/name
    dst=MEDIA/name
    wav=src/'hits.wav'
    effects([name],wav,OUT)
    ff('-i',src/'raw.mp4','-i',wav,'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac',
       '-b:a','128k','-ar','48000','-movflags','+faststart',dst.with_suffix('.mp4'))
    wav.unlink()
    # Silent copy plays in VS Code installations lacking an AAC decoder.
    ff('-i',src/'raw.mp4','-c:v','copy','-an','-movflags','+faststart',MEDIA/(name+'-silent.mp4'))
    if name not in ('before','restore','studio'):return
    for i in SHOTS:
        size='600x416' if name=='before' else '1200x940'
        ff('-f','rawvideo','-pixel_format','bgra','-video_size',size,'-i',src/f'{i}.bgra',
           '-vf','format=rgb24','-frames:v','1',MEDIA/f'{name}-{i}.png')


def seed_clip(exe):
    record=json.loads(gzip.decompress((REPORT/'seed-207202.json.gz').read_bytes()))
    if record['weights']!=model()['weights'] or record['rule']!='F2':raise ValueError('Model changed')
    replay(exe,CLIP,record)


def generate():
    started=time.time()
    MEDIA.mkdir(exist_ok=True,parents=True)
    REPORT.mkdir(exist_ok=True)
    update('running','DAT の全画像・深度と透過を検査中',started,0,limit=TOTAL)
    launch()
    prepare()
    if not FF.exists():prepare_video()
    update('running','実行時の座標を記録するビルドを準備中',started,1,limit=TOTAL)
    exe=build(True,True,post=True,audit=True)
    counts={k:0 for k in LENGTHS}
    for k in counts:
        if (OUT/k).is_dir():(OUT/k/'frames.done').write_text('0')
    with ThreadPoolExecutor(max_workers=len(JOBS)) as pool:
        tasks={name:pool.submit(replay,exe,name) for name in JOBS}
        tasks[CLIP]=pool.submit(seed_clip,exe)
        while True:
            for k,task in tasks.items():
                if task.done():
                    task.result()
                    counts[k]=LENGTHS[k]
                else:
                    try:counts[k]=int((OUT/k/'frames.done').read_text())
                    except (OSError,ValueError):pass
            update('running','補正前・補正後・反射素材・高架上下の描画',started,2,frames=sum(counts.values()),limit=TOTAL)
            if all(t.done() for t in tasks.values()):
                for t in tasks.values():t.result()
                break
            time.sleep(1)
    update('running','全フレームの得点・操作・座標・発音を照合中',started,3,frames=TOTAL,limit=TOTAL)
    save(OUT/'verified.json',check())
    update('running','効果音と静止画を出力中',started,4,frames=TOTAL,limit=TOTAL)
    for name in LENGTHS:video(name)
    update('running','比較表と日本語プレビューを生成中',started,5,frames=TOTAL,limit=TOTAL)
    from phase22.report import report
    report()
    update('complete','描画検証・比較映像の出力完了',started,6,frames=TOTAL,limit=TOTAL)


def main():
    import msvcrt
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=('generate','preview','live'))
    action=parser.parse_args().action
    OUT.mkdir(exist_ok=True)
    if action=='preview' and (OUT/'index.html').exists():
        return os.startfile(OUT/'index.html')
    with (OUT/'graphics.lock').open('a+b') as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        if action=='live':
            prepare()
            return print(verify(model(),exe=build(True,True,audit=True),seconds=0,watch=True))
        try:generate()
        except BaseException as err:
            d=read(STATE)
            update('paused' if isinstance(err,KeyboardInterrupt) else 'error','処理停止',d['start'],d['step'],
                   frames=d['frames'],limit=TOTAL)
            raise
    if action=='preview':os.startfile(OUT/'index.html')


if __name__=='__main__':main()
