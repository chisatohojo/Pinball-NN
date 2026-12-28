"""One transaction per checkpoint. Keep replays in the same transaction as the scores."""
import gzip
import json
import msvcrt
import os
import queue
import signal
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from runner import save,read
from phase2.native import FIELDS,build,play,split
from phase21.trial import original
from phase23.archive import winner
from phase24.status import (FIRST,END,COUNT,WORKERS,OUT,STATE,PAUSE,GOAL,PREVIOUS,
                            launch,request_pause)

DB=OUT/'games.sqlite3'
KEYS=['seed','seconds',*FIELDS]
COLUMNS=','.join(KEYS)
INSERT=f"INSERT INTO games ({COLUMNS}) VALUES ({','.join('?' for k in KEYS)})"


def frozen():
    m=winner()
    if (m['rule'],m['method'],m['generation'],m['member'],m['hidden'])!=('F2','cem32',89,1,32) or m['weights']!=original()['weights']:
        raise ValueError('Unexpected Phase 2.3 model')
    return {k:v for k,v in m.items() if k not in ('replay','requested','actions')}


def initialize(db,model):
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA journal_mode=WAL')
    db.execute('PRAGMA synchronous=FULL')
    db.executescript(f"""
    CREATE TABLE IF NOT EXISTS games(seq INTEGER PRIMARY KEY,
        {','.join(k+' INTEGER NOT NULL' for k in KEYS)}, UNIQUE(seed),
        CHECK(seed >= {FIRST} AND seed < {END} AND ended=1 AND seconds=0 AND ticks>0));
    CREATE TABLE IF NOT EXISTS records(seed INTEGER PRIMARY KEY, replay BLOB NOT NULL);
    CREATE TABLE IF NOT EXISTS failures(seed INTEGER, stamp REAL, error TEXT);
    CREATE TABLE IF NOT EXISTS checkpoint(id INTEGER PRIMARY KEY, model TEXT, elapsed REAL, finished REAL);
    """)
    db.execute('INSERT OR IGNORE INTO checkpoint VALUES(1,?,0,NULL)',(json.dumps(model),))
    meta=db.execute('SELECT * FROM checkpoint WHERE id=1').fetchone()
    if json.loads(meta['model'])!=model:raise ValueError('Checkpoint belongs to a different model')
    db.commit()
    return meta


def restore(db):
    lanes=[0]*WORKERS
    for seed, in db.execute('SELECT seed FROM games ORDER BY seed'):
        i=(seed-FIRST)%WORKERS
        if seed!=FIRST+i+WORKERS*lanes[i]:raise ValueError(f'Broken checkpoint at {seed}')
        lanes[i]+=1
    best=db.execute(f'SELECT {COLUMNS} FROM games ORDER BY score DESC,seq LIMIT 1').fetchone()
    hits=db.execute('SELECT count(*) FROM games WHERE score>=?',(GOAL,)).fetchone()[0]
    return lanes,dict(best) if best else None,hits


def record(db,model,row,trace,best):
    if row['ended']!=1 or row['seconds'] or len(trace)!=(row['ticks']+1)//2:raise ValueError(row)
    db.execute(INSERT,tuple(row[k] for k in KEYS))
    high=best is None or row['score']>best['score']
    if high or row['score']>=GOAL:
        m=dict(model,replay=row,**split(trace))
        data=gzip.compress(json.dumps(m,separators=(',',':')).encode(),mtime=0)
        db.execute('INSERT INTO records VALUES (?,?)',(row['seed'],data))
        db.commit()
    return row if high else best


def simulate(db,model,exe):
    meta=initialize(db,model)
    lanes,best,hits=restore(db)
    done=sum(lanes)
    start=time.monotonic()
    pending={}
    ready=queue.Queue()
    attempts={}
    fatal=None
    last=start
    def update(stage,task):
        nonlocal last
        last=time.monotonic()
        elapsed=meta['elapsed']+(last-start if not meta['finished'] else 0)
        now=time.time()
        finished=meta['finished'] or (now if done==COUNT else None)
        db.execute('UPDATE checkpoint SET elapsed=?,finished=? WHERE id=1',(elapsed,finished))
        db.commit()
        state=dict(stage=stage,task=task,pid=os.getpid(),done=done,updated=now,elapsed=elapsed,
                   finished=finished,active=len(pending),lanes=lanes,best=best,hits=hits)
        save(STATE,state)
        return state
    def submit(i):
        seed=FIRST+i+WORKERS*lanes[i]
        if seed>=END or fatal or PAUSE.exists():return
        job=pool.submit(play,'F2',model['weights'],seed,exe=exe,seconds=0)
        pending[job]=(i,seed)
        job.add_done_callback(ready.put)
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for i in range(WORKERS):submit(i)
        update('running','固定モデルでプレイ中')
        while pending:
            try:job=ready.get(timeout=0.5)
            except queue.Empty:job=None
            milestone=False
            if job:
                i,seed=pending.pop(job)
                try:
                    row,trace=job.result()
                    if row['seed']!=seed or row['ended']!=1:raise ValueError(row)
                except Exception as err:
                    attempts[seed]=attempts.get(seed,0)+1
                    db.execute('INSERT INTO failures VALUES (?,?,?)',(seed,time.time(),str(err)))
                    db.commit()
                    if attempts[seed]>=3:fatal=err
                else:
                    best=record(db,model,row,trace,best)
                    lanes[i]+=1
                    done+=1
                    hits+=int(row['score']>=GOAL)
                    milestone=done%100000==0 or row['score']>=GOAL or (best is row and row['score']>PREVIOUS)
                    if milestone:
                        print(done,'HIT' if row['score']>=GOAL else 'progress',seed,row['score'],'best',best['seed'],best['score'],'hits',hits,flush=True)
                submit(i)
            if milestone or time.monotonic()-last>=0.8:
                if PAUSE.exists() or fatal:update('pausing','進行中の試合を保存中')
                else:update('running','固定モデルでプレイ中　／　各担当の完了試合を自動保存')
    if fatal:
        update('error','再試行に失敗しました')
        raise fatal
    if done<COUNT:return update('paused','保存しました。再開時は次の未完了試合から続けます。')
    return update('processing','全試合終了　／　集計・再現性検証中')


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'run.lock').open('a+b') as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        PAUSE.unlink(missing_ok=True)
        signal.signal(signal.SIGINT,lambda *_:request_pause())
        state=read(STATE) if STATE.exists() else {}
        save(STATE,dict(state,stage='starting',updated=time.time(),pid=os.getpid(),task='モデルと保存データを照合中'))
        try:
            launch()
            with closing(sqlite3.connect(DB)) as db:
                state=simulate(db,frozen(),build(endurance=True,lean=True))
                if state['stage']=='processing':
                    from phase24.finish import finish
                    finish(db,state)
        except BaseException as err:
            save(STATE,dict(read(STATE),stage='error',active=0,task=str(err)[:70],updated=time.time()))
            raise


if __name__=='__main__':main()
