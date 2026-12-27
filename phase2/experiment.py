"""Paired 24-process experiment. All outputs belong to out2/."""
import argparse
import csv
import time
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from phase2.progress import notify, launch
from statistics import mean, median

from runner import BASE, RUNS, read, save
from evolution import METHODS, initialize, sample, update
from phase2.native import OUT, build, play, split, verify

SEEDS=list(range(50001,50011))
RULES=['F0','F1','F2']
ROOT=OUT/'experiment'
SOURCES=BASE/'phase2'/'sources'


def seed_model(name):
    return read(SOURCES/f'{name}.json')


def stats(rows):
    scores=[r['score'] for r in rows]
    totals={k:sum(r[k] for r in rows) for k in ('ticks','left','right','deny_l','deny_r','held_l','held_r')}
    l,r=totals['left'],totals['right']
    denied=totals['deny_l']+totals['deny_r']
    seconds=totals['ticks']/120
    frames=sum((r['ticks']+1)//2 for r in rows)
    return dict(games=len(rows),peak=max(scores),avg=round(mean(scores),2),median=median(scores),
                wins=sum(v>=10000000 for v in scores),capped=sum(1-r['ended'] for r in rows),
                seconds=round(seconds/len(rows),3),pps=round((l+r)/seconds,4),
                rejection=round(denied/max(1,l+r+denied),6),left_share=round(l/max(1,l+r),6),
                right_share=round(r/max(1,l+r),6),left_duty=round(totals['held_l']/frames,6),
                right_duty=round(totals['held_r']/frames,6))


def model(rule,method,g,i,w,result):
    row,trace=result
    return dict(rule=rule,method=method,generation=g,member=i,weights=w,hidden=len(w)//8,
                replay=row,**split(trace))


def evaluate(pool,rule,method,stage,source):
    folder=ROOT/rule/method/stage
    if (folder/'summary.json').exists():
        return
    seeds=SEEDS.copy()
    if stage=='before':
        seeds.append(source['replay']['seed'])
    label=f'{rule} {method} {stage} 評価'
    notify('evaluating',label,0,len(seeds),workers=pool._max_workers,force=True)
    jobs=[pool.submit(play,rule,source['weights'],s) for s in seeds]
    by_seed={}
    for done,job in enumerate(as_completed(jobs),1):
        seed=seeds[jobs.index(job)]
        m=model(rule,method,source['generation'],source['member'],source['weights'],job.result())
        if stage=='before' and rule=='F0' and seed==seeds[-1]:
            if source['actions']!=m['actions'] or source['replay']['score']!=m['replay']['score']:
                raise RuntimeError('F0 incompatible')
        by_seed[seed]=m['replay']
        save(folder/f'{seed}.json',m)
        notify('evaluating',label,done,len(seeds),workers=pool._max_workers)
    rows=[by_seed[s] for s in seeds]
    save(folder/'summary.json',dict(**stats(rows[:10]),rows=rows))
    print('EVAL',rule,method,stage,stats(rows[:10])['avg'],max(r['score'] for r in rows),flush=True)


def start_state(rule,name):
    state=initialize(name,64,3600)
    w=seed_model(name)['weights']
    state.update(rule=rule,best=w)
    if name=='ga8':
        state.update(parents=[w])
    else:
        state.update(mean=w.copy())
    return state


def generation(pool,state):
    start=time.perf_counter()
    g,rule,name=state['generation']+1,state['rule'],state['method']
    folder=ROOT/rule/name
    target=folder/'trials'/f'{g:04}'
    target.mkdir(exist_ok=True,parents=True)
    pop=sample(state,g)
    label=f'{rule} {name} 第{g}世代'
    notify('running',label,0,workers=pool._max_workers,force=True)
    jobs=[pool.submit(play,rule,w,10000+2*g+j) for w in pop for j in range(2)]
    for done,job in enumerate(as_completed(jobs),1):
        job.result()
        notify('running',label,done,workers=pool._max_workers)
    pairs=[job.result() for job in jobs]
    rows=[p[0] for p in pairs]
    # A-P codes store two independent 2-bit states per 60 Hz decision.
    traces=zlib.compress(b'\n'.join(p[1] for p in pairs),1)
    (target/'inputs.z').write_bytes(traces)
    with (target/'games.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['member',*rows[0]])
        for i,row in enumerate(rows):
            writer.writerow([i//2,*row.values()])
    idx=max(range(len(rows)),key=lambda i:rows[i]['score'])
    champion=model(rule,name,g,idx//2,pop[idx//2],pairs[idx])
    score=rows[idx]['score']
    save(target/'winner.json',champion)
    if score>state['maximum']:
        state.update(maximum=score,best=champion['weights'],best_gen=g)
        save(folder/'records'/f'{g:04}.json',champion)
        save(folder/'best.json',champion)
        high=ROOT/rule/'record.json'
        if not high.exists() or score>read(high)['replay']['score']:
            save(high,champion)
            first=high.with_name('first-10m.json')
            if score>=10000000 and not first.exists():
                save(first,champion)
            verify(champion)
            print(f'RECORD {rule} {name} g{g} {score:,} seed={rows[idx]["seed"]}',flush=True)
    ranked=[]
    for i,w in enumerate(pop):
        a,b=[row['score'] for row in rows[2*i:2*i+2]]
        ranked.append((.8*max(a,b)+.1*(a+b),w))
    ranked.sort(key=lambda p:p[0],reverse=True)
    if name=='ga8':
        state['parents']=[p[1] for p in ranked[:16]]
    else:
        update(ranked,state['mean'],state['spread'])
    elapsed=time.perf_counter()-start
    state.update(generation=g,elapsed=state['elapsed']+elapsed)
    metrics=dict(generation=g,**stats(rows),best=state['maximum'],wall=round(elapsed,4),speed=round(len(rows)/elapsed,2))
    save(target/'metrics.json',metrics)
    save(folder/'state.json',state)
    if g%10==0 or g==1:
        save(folder/'checkpoints'/f'{g:04}.json',state)
    print(f"{rule} {name} {g:3} peak={score:,} best={state['maximum']:,} wins={metrics['wins']} speed={metrics['speed']}",flush=True)


def run(workers):
    import msvcrt
    ROOT.mkdir(exist_ok=True,parents=True)
    with (ROOT/'training.lock').open('a+b') as lock, ThreadPoolExecutor(workers) as pool:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        if (ROOT/'completed.json').exists():
            print('Phase 2 already complete.')
            return
        resume=any(ROOT.glob('F*/*/state.json'))
        notify('resuming' if resume else 'running','実験の再開' if resume else '準備中',workers=workers,force=True)
        launch()
        build()
        for rule in RULES:
            for name in METHODS:
                evaluate(pool,rule,name,'before',seed_model(name))
        states=[]
        for name in METHODS:
            for rule in RULES[1:]:
                path=ROOT/rule/name/'state.json'
                states.append(read(path) if path.exists() else start_state(rule,name))
        for g in range(1,101):
            for st in states:
                if (OUT/'STOP').exists():
                    notify('paused','世代終了後に停止',workers=workers,force=True)
                    return
                if st['generation']<g:
                    generation(pool,st)
                if g in (50,100):
                    folder=ROOT/st['rule']/st['method']
                    snapshot=read(folder/'checkpoints'/f'{g:04}.json')
                    best=read(folder/'records'/f"{snapshot['best_gen']:04}.json")
                    evaluate(pool,st['rule'],st['method'],f'after{g}',best)
        save(ROOT/'completed.json',dict(games=102400,workers=workers,time=time.time()))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--workers',type=int,default=24)
    args=parser.parse_args()
    try:
        run(args.workers)
    except KeyboardInterrupt:
        notify('interrupted','ユーザーによる中断',force=True)
        raise
    except Exception:
        from phase2.progress import locked
        if not locked():
            notify('error','異常停止',force=True)
        raise
