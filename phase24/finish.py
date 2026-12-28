"""Audit the sealed game table, then replay every record with the independent journal."""
import csv
import gzip
import hashlib
import json
import sqlite3
import tempfile
import time
from contextlib import closing
from pathlib import Path

from runner import BASE,read,save
from phase2.native import build,verify
from phase21.trial import clock
from phase24.run import COLUMNS,DB,frozen,restore
from phase24.status import STATE,OUT,REPORT,FIRST,END,COUNT,WORKERS,PREVIOUS,GOAL


def median(db,expr,n):
    values=db.execute(f'SELECT {expr} AS v FROM games ORDER BY v LIMIT ? OFFSET ?',
                      (2-n%2,(n-1)//2)).fetchall()
    return sum(v[0] for v in values)/len(values)


def stats(db):
    if db.execute('PRAGMA integrity_check').fetchall()[0][0]!='ok':raise ValueError('Database integrity')
    check=dict(db.execute("""SELECT count(*) AS total,count(distinct seed) AS seeds,
        min(seed) AS first,max(seed) AS last,min(seq) AS start_seq,max(seq) AS end_seq,
        sum(ended<>1 OR seconds<>0 OR ticks<=0 OR shots<1 OR moving<12 OR score<0) AS invalid
        FROM games""").fetchone())
    if check!=dict(total=COUNT,seeds=COUNT,first=FIRST,last=END-1,start_seq=1,end_seq=COUNT,invalid=0):
        raise ValueError(check)
    check['failed_attempts']=db.execute('SELECT count(*) FROM failures').fetchone()[0]
    lanes,best,hits=restore(db)
    wanted=list(db.execute(f"""SELECT seq,seed FROM (
        SELECT seq,seed,score,max(score) OVER(ORDER BY seq ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prev
        FROM games) WHERE prev IS NULL OR score>prev OR score>={GOAL} ORDER BY seq"""))
    if sorted(r['seed'] for r in wanted)!=[r[0] for r in db.execute('SELECT seed FROM records ORDER BY seed')]:
        raise ValueError('Record set mismatch')
    s=dict(db.execute(f"""SELECT avg(score) AS mean, min(score) AS minimum, avg(ticks)/120 AS mean_seconds,
        sum(ticks)/120.0 AS total_seconds,avg(score*7200.0/ticks) AS mean_points_minute,
        sum(score)*7200.0/sum(ticks) AS pooled_points_minute,
        sum(score>{PREVIOUS}) AS above_previous FROM games""").fetchone())
    longest=dict(db.execute(f'SELECT {COLUMNS} FROM games ORDER BY ticks DESC,seq LIMIT 1').fetchone())
    buckets=dict(db.execute('SELECT score/1000000,count(*) FROM games GROUP BY 1'))
    distribution=[buckets.get(i,0) for i in range(max(buckets)+1)]
    if sum(distribution)!=COUNT or sum(distribution[100:])!=hits:raise ValueError('Distribution mismatch')
    # Stream all integer fields into a portable digest, independent of WAL/file layout.
    digest=hashlib.sha256()
    for r in db.execute(f'SELECT seq,{COLUMNS} FROM games ORDER BY seq'):
        digest.update((','.join(map(str,r))+'\n').encode('ascii'))
    summary=dict(**s,checks=check,workers=WORKERS,lanes=lanes,best=best,longest=longest,hits=hits,
                 previous=PREVIOUS,median=median(db,'score',COUNT),median_seconds=median(db,'ticks',COUNT)/120,
                 median_points_minute=median(db,'score*7200.0/ticks',COUNT),distribution=distribution,
                 games_sha256=digest.hexdigest())
    return summary,wanted


def check_replay(data,row,model,exe,folder):
    replay=json.loads(gzip.decompress(data))
    length=(row['ticks']+1)//2
    if (replay['replay']!=row or any(replay[k]!=v for k,v in model.items()) or
        any(len(replay[k])!=length for k in ('requested','actions'))):raise ValueError(row)
    verify(replay,exe=exe,trace_dir=folder,seconds=0)
    crossing=None
    with (folder/'timeline.csv').open() as f:
        for event in csv.DictReader(f):
            if crossing is None and int(event['score'])>=GOAL:crossing=int(event['tick'])
    if ((int(event['tick']),int(event['score']))!=(row['ticks'],row['score'])
            or (crossing is not None)!=(row['score']>=GOAL)):
        raise ValueError('Timeline mismatch')
    return dict(seed=row['seed'],score=row['score'],ticks=row['ticks'],duration=clock(row['ticks']),
                decisions=length,crossing_tick=crossing,sha256=hashlib.sha256(data).hexdigest())


def audit(db,update):
    model=frozen()
    s,wanted=stats(db)
    meta=db.execute('SELECT * FROM checkpoint WHERE id=1').fetchone()
    if not meta['finished'] or json.loads(meta['model'])!=model:raise ValueError('Incomplete checkpoint')
    s.update(elapsed=meta['elapsed'],finished=meta['finished'],verified=[])
    exe=build(endurance=True)
    root=OUT/'records'
    root.mkdir(exist_ok=True)
    for i,(seq,seed) in enumerate(wanted,1):
        update(f'全操作を照合中　{i} / {len(wanted)}　 seed {seed}')
        row=dict(db.execute(f'SELECT {COLUMNS} FROM games WHERE seed=?',(seed,)).fetchone())
        data=db.execute('SELECT replay FROM records WHERE seed=?',(seed,)).fetchone()[0]
        result=check_replay(data,row,model,exe,OUT/'verified'/str(seed))
        path=root/f'seed-{seed}.json.gz'
        if path.exists() and path.read_bytes()!=data:raise ValueError(path)
        if not path.exists():
            tmp=path.with_suffix('.tmp')
            tmp.write_bytes(data)
            tmp.replace(path)
        s['verified'].append(dict(seq=seq,**result))
    s['first_hit']=next((r for r in s['verified'] if r['crossing_tick']),None)
    if sum(bool(r['crossing_tick']) for r in s['verified'])!=s['hits']:raise ValueError('Hits')
    return s


def finish(db,state):
    def update(task):
        save(STATE,dict(state,updated=time.time(),task=task))
    s=audit(db,update)
    for key in ('best','hits','lanes'):
        if s[key]!=state[key]:raise ValueError(key)
    save(OUT/'audit.json',s)
    s['movies']=[]
    if s['hits']:
        from phase24.movie import export
        s['movies']=export(s,update)
    update('日本語レポートを作成中')
    from phase24.preview import publish
    publish(s,OUT)
    save(STATE,dict(state,stage='complete',updated=time.time(),task=f"全試合を検査し、保存した {len(s['verified'])} 試合の全操作が一致しました。"))
    print('COMPLETE',s['checks'],s['best'],s['hits'],flush=True)


def recheck():
    local=(OUT/'summary.json').exists()
    root=OUT if local else REPORT
    s=read(root/'summary.json')
    model=frozen()
    if local and DB.exists():
        with closing(sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True)) as db:
            db.row_factory=sqlite3.Row
            check,wanted=stats(db)
            if any(s[k]!=v for k,v in check.items()) or [tuple(r) for r in wanted]!=[(r['seq'],r['seed']) for r in s['verified']]:
                raise ValueError('Audit mismatch')
    exe=build(endurance=True)
    with tempfile.TemporaryDirectory() as folder:
        for result in s['verified']:
            data=(root/'records'/f"seed-{result['seed']}.json.gz").read_bytes()
            row=json.loads(gzip.decompress(data))['replay']
            if dict(seq=result['seq'],**check_replay(data,row,model,exe,Path(folder)))!=result:raise ValueError(result)
    print('Verified',len(s['verified']),'full replays. Best',s['best']['score'])


if __name__=='__main__':recheck()
