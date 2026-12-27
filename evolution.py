"""Peak-oriented CEM and genetic search with a common warm start."""
import random
import statistics as stats
import time

from results import append, summarize
from runner import REFERENCE, RUNS, ENGINE_INFO, read, save

METHODS = {'cem8': 8, 'cem16': 16, 'cem32': 32, 'ga8': 8}
STATUS = RUNS / 'progress.json'


def expand(weights, hidden):
    # Preserve the original decision function. New units have zero output weight.
    rng = random.Random(714)
    extra = hidden - 8
    return (weights[:56] + [rng.gauss(0, .7) for _ in range(7*extra)]
            + weights[56:64] + [0.] * extra + [weights[-1]])


def update(population, mean, spread):
    elite = [w for _,w in sorted(population,key=lambda x:x[0],reverse=True)[:max(2,len(population)//4)]]
    for k, col in enumerate(zip(*elite)):
        mean[k] = 0.25*mean[k] + 0.75*stats.mean(col)
        spread[k] = max(0.035, 0.4*spread[k]+0.6*stats.pstdev(col))


def sample(state, g):
    rng = random.Random(2841 + g)
    best = state['best']
    size = state['size']
    result = [best]
    if state['method'] == 'ga8':
        parents = state['parents']
        result += parents[:max(1, size//16)]
        while len(result) < size:
            a, b = rng.choices(parents, k=2)
            scale = rng.choice([.025, .065, .15, .3])
            child = [rng.choice((x,y)) + (rng.gauss(0,scale) if rng.random()<.25 else 0)
                     for x,y in zip(a,b)]
            result.append(child)
    else:
        result.append(state['mean'][:])
        while len(result) < size:
            if len(result) % 4 == 0:
                scale = rng.choice([.01,.03,.08])
                result.append([rng.gauss(x,scale) for x in best])
            else:
                result.append([rng.gauss(m,s) for m,s in zip(state['mean'], state['spread'])])
    return result


def initialize(method, size, seconds):
    hidden = METHODS[method]
    w = expand(read(REFERENCE)['weights'], hidden)
    state = dict(method=method, size=size, generation=0, seconds=seconds, engine=ENGINE_INFO,
                 best=w, maximum=-1, elapsed=0.)
    if method == 'ga8':
        state.update(parents=[w])
    else:
        state.update(mean=w[:], spread=[.22]*(7*hidden) + [.48/hidden**.5]*hidden + [.12])
    return state


def generation(pool, records, folder, state):
    start = time.perf_counter()
    g = state['generation']+1
    method = state['method']
    population = sample(state, g)
    samples = records.play(pool, folder, method, g, population, [1000+2*g,1001+2*g],
                           seconds=state['seconds'])
    rows = [m['replay'] for pair in samples for m in pair]
    winner = max((m for pair in samples for m in pair), key=lambda m:m['replay']['score'])
    ranked = []
    for w, pair in zip(population, samples):
        scores = [m['replay']['score'] for m in pair]
        ranked.append((.8*max(scores)+.2*stats.mean(scores), w))
    ranked.sort(key=lambda pair:pair[0], reverse=True)
    if method == 'ga8':
        state['parents'] = [w for _,w in ranked[:max(2,len(population)//4)]]
    else:
        update(ranked, state['mean'], state['spread'])
    if winner['replay']['score'] > state['maximum']:
        state.update(maximum=winner['replay']['score'], best=winner['weights'])
        save(folder / 'best.json', winner)
    save(folder / 'models' / f'{g:04}.json', winner)
    elapsed = time.perf_counter()-start
    metrics = dict(generation=g, **summarize(rows), best=state['maximum'],
                   wall_seconds=round(elapsed, 4), games_per_second=round(len(rows)/elapsed, 2))
    append(folder / 'generations.csv', metrics)
    state.update(generation=g, elapsed=state['elapsed']+elapsed, latest=metrics)
    save(folder / 'state.json', state)
    if g % 10 == 0:
        save(folder / 'checkpoints' / f'{g:04}.json', state)
    print(f"{method:6} {g:3}  max {metrics['maximum']:>10,}  best {state['maximum']:>10,}  "
          f"mean {metrics['mean']:>9,.0f}  {metrics['games_per_second']:.1f} games/s", flush=True)


def recover(folder, done):
    # Remove rows from an interrupted generation before deterministic resampling.
    for name, index in [('games.csv',1), ('generations.csv',0)]:
        path = folder / name
        if path.exists():
            with path.open('rb+') as stream:
                stream.readline()
                while True:
                    pos = stream.tell()
                    line = stream.readline()
                    if not line:
                        break
                    fields = line.split(b',')
                    if len(fields)<=index or not fields[index].isdigit() or int(fields[index])>done:
                        stream.truncate(pos)
                        break


def train(pool, records, methods, size, generations, seconds, workers):
    states = {}
    for name in methods:
        folder = RUNS / name
        path = folder / 'state.json'
        state = read(path) if path.exists() else initialize(name, size, seconds)
        if (state['size'], state['seconds'], state['engine']) != (size, seconds, ENGINE_INFO):
            raise ValueError(f'{name}: engine, size or time limit changed. Use the original settings.')
        recover(folder, state['generation'])
        states[name] = state

    def progress(status):
        save(STATUS, dict(status=status, workers=workers, size=size, target=generations,
                          updated=time.time(), high=records.high,
                          methods={n:{k:s.get(k) for k in ('generation','elapsed','latest','maximum')}
                                   for n,s in states.items()}))

    try:
        progress('running')
        for g in range(1, generations+1):
            for name,state in states.items():
                if state['generation'] >= g:
                    continue
                if (RUNS / 'STOP').exists():
                    progress('paused')
                    return False
                generation(pool, records, RUNS / name, state)
                if g in (1, max(1,generations//2), generations):
                    save(RUNS / name / 'checkpoints' / f'{g:04}.json', state)
                progress('running')
        progress('complete')
        return True
    except BaseException:
        progress('interrupted')
        raise
