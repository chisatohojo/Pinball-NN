"""Reproduce Phase 2.2 and Phase 2.3 from the same immutable F2 record."""
import argparse
import hashlib
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from runner import BASE,save,read
from phase2.native import build,verify
from phase2.video import FF,ff,prepare_video
from phase21.trial import RESULT,clock
from phase22.release import model

HERE=BASE/'phase23'
REPORT=HERE/'results'
OUT=BASE/'out23'
SHOTS=[232399,14707,11759,2426,4500]
STYLES={'base':3,'reference':3,'corrected':5}


def node(script,*args):
    subprocess.run(['node',script,*args],cwd=BASE,check=True)


def sha(path):
    with path.open('rb') as f:
        h=hashlib.sha256()
        for block in iter(lambda:f.read(1<<20),b''):h.update(block)
        return h.hexdigest()


def capture(exe,name):
    folder=OUT/name
    folder.mkdir(exist_ok=True)
    a,b=(0,0) if name=='base' else (14400,15000)
    (folder/'draw.txt').write_text(' '.join(map(str,[STYLES[name],a,b,*SHOTS])))
    for codec in ['gpu','cpu']:
        (folder/'encoder.txt').write_text(codec)
        try:
            result=verify(model(),exe=exe,seconds=0,trace_dir=folder)
            break
        except RuntimeError as error:
            if codec=='cpu' or not b or 'replay mismatch' in str(error):raise
    signature=sha(folder/'frames.tsv')
    if signature!=read(RESULT/'summary.json')['frames_sha256']:
        raise RuntimeError(name+' frame data changed')
    print(name,result['score'],signature,flush=True)
    if b:
        ff('-i',folder/'raw.mp4','-c:v','copy','-an','-movflags','+faststart',OUT/(name+'.mp4'))
    return result


def report():
    REPORT.mkdir(exist_ok=True)
    checks={}
    for file in ('frames.tsv','events.tsv','positions.csv','balls.csv','edges.csv','parts.csv','planes.csv','grid.txt'):
        a,b=[sha(OUT/folder/file) for folder in ('reference','corrected')]
        if a!=b:raise ValueError(file)
        checks[file]=a
    if checks['frames.tsv']!=read(RESULT/'summary.json')['frames_sha256']:raise ValueError('Simulation changed')
    save(REPORT/'checks.json',checks)
    node(HERE/'report.js')
    page=(HERE/'preview.html').read_text(encoding='utf8')
    if (REPORT/'challenge.json').exists():
        data=read(REPORT/'challenge.json')
        best=data['best']
        result=f"""<h2>1億点チャレンジ　{data['count']:,}試合</h2>
        <p>F2の重みを固定し、seed {data['first']}～{data['last']} で実施しました。
        最高は <b>{best['score']:,}点</b>（seed {best['seed']}、{clock(best['ticks'])}）。
        1億点到達は {data['hits']:,}試合です。最高記録の実時間再生は 29_phase23_best.cmd から起動できます。</p>
        <div class="links"><a href="../phase23/results/challenge.json">試験結果</a>
        <a href="../phase23/results/records/seed-{best['seed']}.json.gz">最高記録のモデルと全操作</a></div>"""
        page=page.replace('<!-- challenge -->',result)
    (OUT/'index.html').write_text(page,encoding='utf8')


def produce(live=None):
    OUT.mkdir(exist_ok=True)
    if not (BASE/'phase2/node_modules/@napi-rs/canvas').exists():
        subprocess.run(['npm.cmd','ci','--no-audit','--no-fund'],check=True,cwd=BASE/'phase2')
    node(BASE/'phase22/bake.js','--for-23')
    exe=build(True,True,audit=True,alignment=True)
    capture(exe,'base')
    node(HERE/'register.js')
    if live is not None:
        return verify(live,exe=exe,seconds=0,watch=True)
    if not FF.exists():prepare_video()
    with ThreadPoolExecutor(2) as pool:list(pool.map(lambda n:capture(exe,n),['reference','corrected']))
    report()


if __name__=='__main__':
    import msvcrt
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['generate','preview','live','winner','report'])
    action=parser.parse_args().action
    OUT.mkdir(exist_ok=True)
    with (OUT/'render.lock').open('a+b') as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        if action=='report':report()
        elif action in ('live','winner'):
            from phase23.archive import winner
            replay=winner() if action=='winner' else model()
            if (OUT/'aligned.pack').exists():
                verify(replay,exe=build(True,True,audit=True,alignment=True),seconds=0,watch=True)
            else:produce(replay)
        elif action!='preview' or not (OUT/'index.html').exists():produce()
    if action=='preview':os.startfile(OUT/'index.html')
