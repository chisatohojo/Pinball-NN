"""Replay the best-so-far policies on the same ten non-training seeds."""
from results import EVAL_SEEDS, summarize
from runner import LIMIT, RUNS, REFERENCE, read, save


def compare(pool, records, methods):
    folder = RUNS / 'comparison'
    summary = {}
    for method in methods:
        source = RUNS / method
        if not (source / 'state.json').exists():
            continue
        state = read(source / 'state.json')
        end = state['generation']
        if end < 1:
            continue
        best = read(REFERENCE)
        for g in range(end+1):
            if g:
                model = read(source / 'models' / f'{g:04}.json')
                if g == 1 or model['replay']['score'] > best['replay']['score']:
                    best = model
            if g not in (0, 1, max(1,end//2), end):
                continue
            label = f'{method}-{g:04}'
            if g == 0 and 'reference' in summary:
                continue
            if g == 0:
                label = 'reference'
            trials, = records.play(pool, folder, label, g, [best['weights']],
                                   EVAL_SEEDS[1:], 'compare-'+label, seconds=LIMIT)
            for trial in trials:
                trial['source_generation'] = best['generation']
                save(folder / label / f"{trial['replay']['seed']}.json", trial)
            rows = [m['replay'] for m in trials]
            summary[label] = dict(source_generation=best['generation'], **summarize(rows), rows=rows)
            print(label, 'max', summary[label]['maximum'], 'mean', summary[label]['mean'], flush=True)
    if not summary:
        raise SystemExit('No completed generation to compare.')
    save(folder / 'summary.json', summary)
    return summary
