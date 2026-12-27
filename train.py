"""Small population cross-entropy search. No third-party Python modules required."""
import argparse
import csv
import json
import math
import random
import statistics as stats
import subprocess
from pathlib import Path
from setup_ai import BASE, EXE, build

RUNS = BASE / 'runs'
GAME = BASE / 'data'
N = 65
CHAMP = RUNS / 'best.json'
STATE = RUNS / 'state.json'
HIGH = RUNS / 'record.json'


def prepare():
    if not (GAME / 'PINBALL.DAT').is_file():
        raise SystemExit('Extract the full archive again. The included Open Cadet data/PINBALL.DAT is missing.')
    if (GAME / 'CADET.DAT').exists():
        raise SystemExit('Please keep only the Open Cadet data in data/.')
    RUNS.mkdir(exist_ok=True)
    if not EXE.is_file() or any((BASE / h).stat().st_mtime > EXE.stat().st_mtime for h in ('agent.h', 'policy.h', 'setup_ai.py')):
        build()


def save(path, value):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, indent=2), encoding='utf-8')
    temp.replace(path)


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def game(weights, seed, seconds, watch=False, random_actions=False):
    result = GAME / 'episode.out'
    result.unlink(missing_ok=True)
    assert len(weights) == N
    request = [seed, seconds, int(random_actions), *weights]
    (GAME / 'episode.in').write_text(' '.join(map(str,request)), encoding='ascii')
    cmd = [str(EXE), '-noaudio', '-sw'] + (['-watch'] if watch else [])
    with (RUNS / 'engine.log').open('w', encoding='utf-8') as log:
        proc = subprocess.run(cmd, cwd=GAME, stdout=log, stderr=subprocess.STDOUT,
                              timeout=seconds+90 if watch else max(seconds,120))
    if watch and proc.returncode == 15:
        raise SystemExit('Playback stopped.')
    if proc.returncode or not result.exists():
        raise SystemExit(f'Runner exit {proc.returncode}. Check runs/engine.log.')
    score, ticks, moving, shots, presses, ended = map(int, result.read_text().split())
    if shots == 0 or moving < 12:
        raise SystemExit('No launch detected. Check data/PINBALL.DAT and runs/engine.log. Training stopped.')
    return dict(score=score, seed=seed, seconds=seconds, ticks=ticks, moving=moving,
                shots=shots, presses=presses, ended=ended)


def run_set(weights, seeds, seconds, phase, gen, member, random_actions=False):
    samples=[]
    for seed in seeds:
        r=game(weights, seed, seconds, random_actions=random_actions)
        samples.append(r)
        if phase in ('train','validation') and (not HIGH.exists() or r['score']>read(HIGH)['replay']['score']):
            save(HIGH, dict(weights=weights, generation=gen, seconds=seconds, replay=r))
        with (RUNS / 'games.csv').open('a', newline='',encoding='utf-8') as file:
            writer=csv.writer(file)
            if file.tell()==0:
                writer.writerow(['phase','generation','member',*r])
            writer.writerow([phase,gen,member,*r.values()])
    return stats.mean(x['score'] for x in samples), samples


def update(population, mean, spread):
    elite = [w for _,w in sorted(population,key=lambda x:x[0],reverse=True)[:max(2,len(population)//4)]]
    for k, col in enumerate(zip(*elite)):
        mean[k] = 0.25*mean[k] + 0.75*stats.mean(col)
        spread[k] = max(0.12, 0.4*spread[k]+0.6*stats.pstdev(col))


def train(generations, size, seconds):
    state = read(STATE) if STATE.exists() else dict(generation=0,mean=[0.0]*N,spread=[0.75]*N,seconds=seconds)
    if state['seconds']!=seconds or (CHAMP.exists() and read(CHAMP)['seconds']!=seconds):
        raise SystemExit('Use the same --seconds as before or rename runs/ for a fresh experiment.')
    mean, spread = state['mean'],state['spread']
    for _ in range(generations):
        g=state['generation']+1
        rng=random.Random(2841+g)
        common=[1000+2*g,1001+2*g]
        population=[]
        for i in range(size):
            weights=[rng.gauss(m,s) for m,s in zip(mean,spread)]
            fitness,_=run_set(weights,common,seconds,'train',g,i)
            population.append((fitness,weights))
            print(f'Generation {g}  {i+1:2}/{size}   mean {fitness:,.0f}',flush=True)
        update(population,mean,spread)
        winner=max(population,key=lambda p:p[0])[1]
        validation,rows=run_set(winner,[31001,31002,31003],seconds,'validation',g,-1)
        if not CHAMP.exists() or validation>read(CHAMP)['mean_score']:
            champ=dict(weights=winner,mean_score=validation,generation=g,seconds=seconds,
                       replay=max(rows,key=lambda r:r['score']))
            save(CHAMP,champ)
            save(RUNS/f'gen-{g:04}.json',champ)
        state['generation']=g
        save(STATE,state)
        print(f"Validation {validation:,.0f}   best {read(CHAMP)['mean_score']:,.0f}",flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['train','watch','evaluate','smoke','record'])
    parser.add_argument('--generations',type=int,default=5)
    parser.add_argument('--size',type=int,default=16)
    parser.add_argument('--seconds',type=int,default=120)
    args=parser.parse_args()
    if args.size<4 or args.generations<1 or not 20<=args.seconds<=3600:
        parser.error('Use size >= 4, generations >= 1, 20 <= seconds <= 3600.')
    model = HIGH if args.command=='record' else CHAMP
    if not model.exists():
        model = BASE / 'reference' / model.name
    if args.command in ('watch','record','evaluate'):
        print('Model:',model)
    prepare()
    if args.command=='smoke':
        print(game([0]*N, 42, 30, watch=True, random_actions=True))
    elif args.command=='train':
        train(args.generations,args.size,args.seconds)
    elif args.command in ('watch','record'):
        best=read(model)
        row=best['replay']
        actual=game(best['weights'],row['seed'],best['seconds'],watch=True)
        print('Recorded score:',row['score'],'Played score:',actual['score'])
        if actual!=row:
            print('Replay differs from the original run.')
    else:
        best=read(model)
        for label,w,rand in [('idle',[0]*N,False),('random',[0]*N,True),('NN',best['weights'],False)]:
            score,rows=run_set(w,range(50001,50011),best['seconds'],label,best['generation'],-1,rand)
            print(f"{label:8} mean {score:,.0f}   max {max(r['score'] for r in rows):,}")


if __name__=='__main__':
    main()
