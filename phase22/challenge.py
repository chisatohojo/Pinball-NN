"""Independent, unbounded F2 replays. Only the simulation seed varies."""
import argparse
import csv
import gzip
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
from threading import get_ident
from runner import save
from phase2.native import build,play,split,verify,FIELDS
from phase21.trial import original,GOAL
from phase22.progress import OUT,launch

ROOT=OUT/'seeds'
STATE=ROOT/'progress.json'


def store(path,data):
    temp=path.with_suffix('.tmp')
    temp.write_bytes(gzip.compress(json.dumps(data,separators=(',',':')).encode(),mtime=0))
    temp.replace(path)


def results(pool,test,seeds,workers):
    # Keep the number of pending games bounded, including on Ctrl+C.
    pending=set()
    while True:
        while len(pending)<workers:
            seed=next(seeds,None)
            if seed is None:break
            pending.add(pool.submit(test,seed))
        if not pending:return
        complete,pending=wait(pending,return_when=FIRST_COMPLETED)
        for job in complete:yield job.result()


def run(first,count,workers,root=ROOT,launch_monitor=None):
    model=original()
    start=time.time()
    dest=root/f'{first}-{count}'
    state=root/'progress.json'
    if launch_monitor is None:launch_monitor=lambda:launch(seeds=True)
    dest.mkdir(parents=True,exist_ok=True)
    if first<=10178<first+count or first<1 or count<1 or workers<1:raise ValueError('Use new positive seeds and positive counts')
    file=dest/'scores.csv'
    if file.exists():
        with file.open() as f:rows=[{k:int(v) for k,v in r.items()} for r in csv.DictReader(f)]
    else:rows=[]
    done={r['seed'] for r in rows}
    if len(done)!=len(rows) or not done.issubset(range(first,first+count)):raise ValueError('Bad checkpoint')
    best=max(rows,key=lambda r:r['score'],default={'score':-1})
    hits=sum(r['score']>=GOAL for r in rows)
    def report(stage):
        save(state,dict(stage=stage,pid=os.getpid(),start=start,updated=time.time(),first=first,
             done=len(rows),total=count,workers=workers,best=best,hits=hits))
    if len(rows)==count and (dest/'summary.json').exists():
        print((dest/'summary.json').read_text(encoding='utf8'))
        launch_monitor()
        return
    report('running')
    launch_monitor()
    exe=build(endurance=True)
    def test(seed):
        d=dest/str(get_ident())
        row,trace=play('F2',model['weights'],seed,exe,d,seconds=0)
        if not row['ended']:raise ValueError('No game over')
        return row,trace
    with file.open('a',newline='') as f, ThreadPoolExecutor(workers) as pool:
        writer=csv.DictWriter(f,fieldnames=FIELDS+['seed','seconds'])
        if f.tell()==0:writer.writeheader()
        last=0
        seeds=(s for s in range(first,first+count) if s not in done)
        for row,trace in results(pool,test,seeds,workers):
            if row['score']>best['score'] or row['score']>=GOAL:
                record=dict(model,replay=row,**split(trace))
                store(dest/f"seed-{row['seed']}.json.gz",record)
                if row['score']>best['score']:best=row
                print('record',row['seed'],row['score'],row['ticks'],flush=True)
            hits+=row['score']>=GOAL
            rows.append(row)
            writer.writerow(row)
            if time.time()-last>=.75:
                last=time.time()
                f.flush()
                report('running')
    winner=json.loads(gzip.decompress((dest/f"seed-{best['seed']}.json.gz").read_bytes()))
    verify(winner,exe=exe,seconds=0,trace_dir=dest/'verified')
    summary=dict(first=first,last=first+count-1,count=len(rows),best=best,hits=hits,
                 mean=sum(r['score'] for r in rows)/len(rows),elapsed=time.time()-start)
    save(dest/'summary.json',summary)
    print(summary)
    report('complete')


if __name__=='__main__':
    import msvcrt
    p=argparse.ArgumentParser()
    p.add_argument('--first',type=int,default=200000)
    p.add_argument('--count',type=int,default=10000)
    p.add_argument('--workers',type=int,default=24)
    args=p.parse_args()
    ROOT.mkdir(exist_ok=True,parents=True)
    with (ROOT/'challenge.lock').open('a+b') as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        try:
            run(args.first,args.count,args.workers)
        except BaseException as err:
            if STATE.exists():
                data=json.loads(STATE.read_text(encoding='utf8'))
                if data['pid']==os.getpid():
                    save(STATE,dict(data,updated=time.time(),stage='paused' if isinstance(err,KeyboardInterrupt) else 'error'))
            raise
