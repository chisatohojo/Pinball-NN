"""Single writer for trial logs, snapshots and personal bests."""
import csv
import statistics as stats
import time
from concurrent.futures import as_completed

from runner import RUNS, TARGETS, LIMIT, REFERENCE, bundle, game, read, save, verify

HIGH = RUNS / 'record.json'
BASELINE = RUNS / 'baseline'
EVAL_SEEDS = [31003, *range(50001, 50011)]


def append(path, row):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open('a', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(row))
        if stream.tell() == 0:
            writer.writeheader()
        writer.writerow(row)


def summarize(rows):
    scores = [r['score'] for r in rows]
    return dict(games=len(rows), maximum=max(scores), mean=round(stats.mean(scores), 2),
                median=stats.median(scores), mean_seconds=round(stats.mean(r['ticks'] for r in rows)/120, 3),
                longest_seconds=round(max(r['ticks'] for r in rows)/120, 3),
                capped=sum(1-r['ended'] for r in rows))


class Records:
    def __init__(self):
        self.high = read(HIGH)['replay']['score'] if HIGH.exists() else -1

    def accept(self, model):
        row = model['replay']
        if row['score'] <= self.high:
            return
        self.high = row['score']
        save(RUNS / 'records' / f'{self.high:012}.json', model)
        save(HIGH, model)
        for goal in TARGETS:
            path = RUNS / 'milestones' / f'{goal}.json'
            if self.high >= goal and not path.exists():
                save(path, model)
                print(f'GOAL {goal:,} saved: {path}', flush=True)
        print(f"RECORD {self.high:,}  {model['method']} g{model['generation']} "
              f"seed={row['seed']}  {row['ticks']/120:.2f}s", flush=True)
        verify(model)

    def play(self, pool, folder, method, generation, population, seeds, phase='train', seconds=LIMIT):
        jobs = {pool.submit(game, weights, seed, seconds): (i, j)
                for i, weights in enumerate(population) for j, seed in enumerate(seeds)}
        slots = [[None]*len(seeds) for _ in population]
        for job in as_completed(jobs):
            i, j = jobs[job]
            row, actions = job.result()
            model = bundle(population[i], row, actions, method, generation, i)
            self.accept(model)
            slots[i][j] = model
            append(folder / 'games.csv', dict(phase=phase, generation=generation, member=i, **row))
        return slots


def evaluate(pool, records):
    ref = read(REFERENCE)
    start = time.perf_counter()
    samples, = records.play(pool, BASELINE, 'reference', ref['generation'], [ref['weights']],
                            EVAL_SEEDS, 'baseline')
    rows = [s['replay'] for s in samples]
    summary = dict(**summarize(rows), common10=summarize(rows[1:]), rows=rows,
                   wall_seconds=round(time.perf_counter()-start, 3))
    for label, random_actions in [('idle', False), ('random', True)]:
        jobs = [pool.submit(game, [0.]*65, seed, LIMIT, random_actions=random_actions)
                for seed in EVAL_SEEDS[1:]]
        controls = [job.result()[0] for job in jobs]
        summary[label] = dict(**summarize(controls), rows=controls)
    save(BASELINE / 'seed31003.json', samples[0])
    save(BASELINE / 'best.json', max(samples, key=lambda m:m['replay']['score']))
    save(BASELINE / 'summary.json', summary)
    for key in ('idle','random','common10'):
        print(f"{key:10} mean {summary[key]['mean']:,.0f}  max {summary[key]['maximum']:,}")
    print('seed 31003', rows[0]['score'])
    return summary
