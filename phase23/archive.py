"""Check the entire range and preserve every record-breaking or 100M episode."""
import csv
import gzip
import json
import statistics
from runner import read,save
from phase2.native import build,verify
from phase21.trial import GOAL,original,clock
from phase23.challenge import FIRST,COUNT,DEST
from phase23.render import REPORT,sha


def collect():
    summary=read(DEST/'summary.json')
    file=DEST/'scores.csv'
    with file.open() as stream:
        rows=[{k:int(v) for k,v in row.items()} for row in csv.DictReader(stream)]
    if sorted(r['seed'] for r in rows)!=list(range(FIRST,FIRST+COUNT)):
        raise ValueError('Incomplete or duplicate seeds')
    if not all(r['ended']==1 and r['seconds']==0 for r in rows):
        raise ValueError('Every game must end naturally')
    scores=[r['score'] for r in rows]
    best=max(rows,key=lambda r:r['score'])
    hits=sum(s>=GOAL for s in scores)
    if best!=summary['best'] or hits!=summary['hits'] or summary['count']!=len(scores):
        raise ValueError('Summary mismatch')
    prev=-1
    wanted=[]
    for r in rows:
        if r['score']>prev or r['score']>=GOAL:wanted.append(r)
        prev=max(prev,r['score'])
    return dict(summary,median=statistics.median(scores),longest=max(rows,key=lambda r:r['ticks']),
                thresholds={str(t):sum(s>=t for s in scores) for t in range(10_000_000,GOAL+1,10_000_000)},
                csv_sha256=sha(file)),wanted


def archive():
    summary,records=collect()
    frozen=original()
    output=REPORT/'records'
    output.mkdir(parents=True,exist_ok=True)
    index=[]
    exe=build(endurance=True)
    for row in records:
        seed=row['seed']
        source=DEST/f'seed-{seed}.json.gz'
        data=source.read_bytes()
        model=json.loads(gzip.decompress(data))
        if model['replay']!=row or any(model[k]!=frozen[k] for k in ('weights','rule','member','method','generation','hidden')):
            raise ValueError(f'Unexpected seed or model {seed}')
        target=output/source.name
        if target.exists() and target.read_bytes()!=data:raise ValueError(f'Conflict at {target}')
        if not target.exists():target.write_bytes(data)
        directory=DEST/'rechecked'/str(seed)
        verify(model,exe=exe,seconds=0,trace_dir=directory)
        hit=None
        with (directory/'timeline.csv').open() as f:
            for event in csv.DictReader(f):
                if int(event['score'])>=GOAL:
                    hit=clock(int(event['tick']))
                    break
        if bool(hit)!=(row['score']>=GOAL):raise ValueError('Threshold check')
        index.append(dict(seed=seed,score=row['score'],duration=clock(row['ticks']),
                          decisions=len(model['actions']),hundred_million=hit,sha256=sha(target)))
    save(REPORT/'challenge.json',dict(summary,workers=24,verified=index))
    print('Verified',len(index),'replays',summary['best'],summary['hits'])


def winner():
    seed=read(REPORT/'challenge.json')['best']['seed']
    file=REPORT/'records'/f'seed-{seed}.json.gz'
    return json.loads(gzip.decompress(file.read_bytes()))


if __name__=='__main__':archive()
