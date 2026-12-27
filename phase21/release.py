"""Double-click entry point for the fixed Phase 2.1 endurance test."""
import argparse
import gzip
import json
import os
import tempfile
import time
from pathlib import Path
from phase2.progress import get,alive
from phase2.video import FF,prepare_video
from phase21 import render,trial
from phase21.render import OUT,FAST,MEDIA,STATE,status,read,verify,build


def check():
    model=json.loads(gzip.decompress((trial.RESULT/'replay.json.gz').read_bytes()))
    with tempfile.TemporaryDirectory() as folder:
        row=verify(model,exe=build(endurance=True),trace_dir=Path(folder),seconds=0)
        trial.check_hour(model,Path(folder))
    print('F2   60 min = 60,415,250   final =',format(row['score'],','),'   decisions =',len(model['actions']))


def finish():
    from phase21 import sound,assets,preview
    s=read(trial.RESULT/'summary.json')
    n=s['decisions']
    start=get(STATE).get('start',time.time())
    def update(task):
        status('finish',task,start,total=n,done=n)
    update('全フレームの再現性を照合中')
    for i in range(3):
        folder=OUT/f'part{i}'
        if (trial.digest(folder/'frames.tsv')!=s['frames_sha256'] or
            trial.digest(folder/'events.tsv')!=trial.digest(OUT/'check2/events.tsv')):
            raise ValueError(f'Mismatched replay or sound events in part {i}')
    update('効果音を合成中')
    if not (MEDIA/'full.mp4').exists():
        sound.mux(OUT/'picture.mp4',sound.track('check2',0,n),'full')
    update('ゲームオーバー前後の映像を生成中')
    sound.ending()
    update('比較画像と編集素材を出力中')
    assets.stills(s)
    assets.compare()
    assets.milestones(s,update)
    preview.preview()
    status('complete','耐久試験・映像出力完了',start,total=n,done=n)
    print(OUT/'index.html')


def run(command):
    import msvcrt
    from phase21.dashboard import launch
    if command=='verify':return check()
    if command=='preview' and get(STATE).get('stage')=='complete' and (OUT/'index.html').exists():
        return os.startfile(OUT/'index.html')
    OUT.mkdir(exist_ok=True)
    with (OUT/'production.lock').open('a+b') as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        previous=get(STATE)
        if previous.get('stage') in ('sim','render','assemble','finish') and alive(previous['pid']):
            raise SystemExit('Export is already running.')
        try:
            if command!='finish':
                launch()
                status('sim','F2 の記録を読み込み中',time.time())
                model=trial.simulate()
                trial.check_hour(model)
                status('assemble','60分の記録と表示補正を照合中',time.time())
                if not FF.exists():prepare_video()
                trial.snapshots(model)
                trial.stats(model)
                render.encode()
            finish()
        except BaseException as exc:
            d=get(STATE)
            status('interrupted' if isinstance(exc,KeyboardInterrupt) else 'error','処理停止',
                   d.get('start',time.time()),total=d.get('total',0),done=d.get('done',0))
            raise
    if command=='preview':os.startfile(OUT/'index.html')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['preview','verify','produce','finish'])
    run(parser.parse_args().command)
