"""One fixed F2 episode. Never update the network or search over seeds."""
import csv
import gzip
import hashlib
import time
from runner import save,read
from phase2.native import FIELDS,play,split
from phase2.release import archived
from phase21.render import FAST,OUT,BASE,build,status,verify

RESULT=BASE/'phase21/results'
GOAL=100_000_000


def original():
    m=archived('F2','record')
    if (m['rule'],m['method'],m['hidden'],m['generation'],m['member'],m['replay']['seed'],
        m['replay']['score'],m['replay']['ticks'])!=('F2','cem32',32,89,1,10178,60415250,432000):
        raise ValueError('Unexpected model')
    return m


def simulate():
    m=original()
    dest=FAST/'result.json'
    if dest.exists():return read(dest)
    exe=build(endurance=True)
    start=time.time()
    status('sim','耐久試験中　終了時刻は未定',start)
    begin=time.perf_counter()
    row,trace=play('F2',m['weights'],m['replay']['seed'],exe,FAST,seconds=0)
    wall=time.perf_counter()-begin
    if not row['ended']:raise ValueError('Did not reach game over')
    result=dict(m,replay=row,**split(trace))
    save(FAST/'runtime.json',dict(seconds=wall,speed=row['ticks']/120/wall))
    save(dest,result)
    return result


def check_hour(model,folder=FAST):
    old=original()
    lines=(folder/'hour.txt').read_bytes().splitlines()
    values=dict(zip(FIELDS,map(int,lines[0].split()+lines[1].split()[1:]),strict=True))
    if any(old['replay'][name]!=v for name,v in values.items()):raise ValueError(values)
    if any(model[name]!=old[name] for name in ('rule','weights','member','method','generation','hidden')):
        raise ValueError('Model changed')
    for k,v in split(lines[2].split()[1]).items():
        if v!=old[k] or not model[k].startswith(v):raise ValueError(k)
    if not model['replay']['ended'] or model['replay']['seed']!=10178:raise ValueError('Incomplete')
    return values


def snapshots(model):
    exe=build(True,True)
    n=len(model['actions'])
    for style in (2,1):
        folder=OUT/f'check{style}'
        folder.mkdir(exist_ok=True)
        if not (folder/'checked.json').exists():
            (folder/'draw.txt').write_text(f'{style} 0 0 30000 215999 {n-1} {n-8} 4500')
            verify(model,exe=exe,seconds=0,trace_dir=folder)
            save(folder/'checked.json',model['replay'])


def digest(path,length=None):
    with path.open('rb') as f:
        return hashlib.sha256(f.read(length)).hexdigest()


def clock(tick):
    sec,ms=divmod(round(tick*1000/120),1000)
    return f'{sec//3600}:{sec//60%60:02}:{sec%60:02}.{ms:03}'


def stats(model):
    hour=check_hour(model)
    row=model['replay']
    with (FAST/'timeline.csv').open() as f:
        changes=list(csv.DictReader(f))
    events=[{k:int(x[k]) for k in ('tick','score','remaining','extra','rank','drain')} |
            {'mission':x['mission'].removesuffix('Controller').removesuffix('PartTwo')} for x in changes]
    if events[-1]['score']!=row['score'] or events[-1]['tick']!=row['ticks']:raise ValueError('Last tick')
    balls,drains,marks,missions=[],[],[],[]
    start=previous=points=0
    prev=events[0]
    for x in events:
        tick=x['tick']
        if x['mission']:missions.append(dict(tick=tick,time=clock(tick),name=x['mission'],score=x['score']))
        while x['score']>=(len(marks)+1)*10000000:
            marks.append(dict(goal=(len(marks)+1)*10000000,score=x['score'],tick=tick,time=clock(tick)))
        if x['drain'] and not prev['drain']:
            kind='通常球' if x['remaining']<prev['remaining'] else ('追加球' if x['extra']<prev['extra'] else 'セーブ')
            drains.append(dict(number=len(drains)+1,ball=4-prev['remaining'],tick=tick,at=clock(tick),
                               interval=clock(tick-previous),kind=kind,score=x['score']))
            previous=tick
        if x['remaining']<prev['remaining']:
            balls.append(dict(number=len(balls)+1,begin=start,end=tick,duration=clock(tick-start),
                              points=x['score']-points,score=x['score']))
            start,points=tick,x['score']
        prev=x
    top=max(events,key=lambda x:x['rank'])
    frames=OUT/'check2/frames.tsv'
    full=digest(frames)
    if digest(OUT/'check1/frames.tsv')!=full:raise ValueError('Graphics altered replay')
    old=BASE/'out2/trace/F2/frames.tsv'
    # An exact byte comparison includes projected ball positions, sprite IDs and text.
    signature='43d3f617bd8f640080ada22d42db0488f8f84e890835577ccd2805eedbf61938'
    if full!=signature:raise ValueError('Unexpected full timeline')
    if old.exists() and digest(old)!=digest(frames,old.stat().st_size):raise ValueError('First hour differs')
    pps=(row['left']+row['right'])*120/row['ticks']
    summary=dict(replay=row,duration=clock(row['ticks']),hour=hour,decisions=len(model['actions']),
                 presses_per_second=round(pps,6),rank=top['rank'],rank_at=clock(top['tick']),
                 goals=marks,hundred_million=next((m['time'] for m in marks if m['goal']==GOAL),None),
                 balls=balls,drains=drains,missions=missions,frames_sha256=full,
                 cause='第3球が左右フリッパーの間から落下。追加球・残球ともに0。')
    RESULT.mkdir(exist_ok=True)
    save(RESULT/'summary.json',summary)
    for k in ('drains','missions','goals','balls'):
        with (RESULT/(k+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=summary[k][0])
            w.writeheader()
            w.writerows(summary[k])
    with (RESULT/'scores.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['tick','score'])
        last=-1
        for x in events:
            if x['score']!=last:
                w.writerow([x['tick'],x['score']])
                last=x['score']
    (RESULT/'replay.json.gz').write_bytes(gzip.compress((FAST/'result.json').read_bytes(),mtime=0))
    return summary


if __name__=='__main__':
    m=simulate()
    check_hour(m)
    snapshots(m)
    print(stats(m)['replay'])
