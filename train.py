"""Windows entry point for Phase 0 and 1."""
import argparse
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from runner import LIMIT, RUNS, game, prepare, read, verify
from results import BASELINE, HIGH, Records, evaluate
from evolution import METHODS, train


def exclusive():
    import msvcrt
    lock = (RUNS / 'writer.lock').open('a+b')
    lock.seek(0)
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        lock.close()
        raise SystemExit('Another training or evaluation process is running.')
    return lock


def main():
    p = argparse.ArgumentParser()
    p.add_argument('command', choices='smoke train evaluate watch record verify monitor compare'.split())
    p.add_argument('--workers', type=int, default=min(os.cpu_count() or 1, 24))
    p.add_argument('--generations', type=int, default=100)
    p.add_argument('--size', type=int, default=64)
    p.add_argument('--seconds', type=int, default=LIMIT)
    p.add_argument('--method', choices=METHODS)
    p.add_argument('--model', type=Path)
    a = p.parse_args()
    if min(a.workers,a.generations)<1 or a.size<4 or not 20<=a.seconds<=LIMIT:
        p.error('workers/generations >= 1, size >= 4, 20 <= seconds <= 3600')
    if a.command == 'monitor':
        from monitor import monitor
        return monitor()
    prepare()
    if a.command == 'smoke':
        print(game([0.]*65, 42, 30, watch=True, random_actions=True)[0])
        return
    if a.command in ('watch','record','verify'):
        path = a.model or (BASELINE / 'seed31003.json' if a.command=='watch' else HIGH)
        if not path.exists() and not a.model and a.command!='watch':
            path = Path(__file__).resolve().parent / 'highlights' / 'best.json'
            if not path.exists():
                path = path.with_name('first-10m.json')
        if not path.exists() and not a.model:
            with exclusive(), ThreadPoolExecutor(a.workers) as pool:
                evaluate(pool, Records())
        print(path)
        verify(read(path), watch=a.command!='verify')
        return
    methods = [a.method] if a.method else list(METHODS)
    with exclusive(), ThreadPoolExecutor(a.workers) as pool:
        records = Records()
        if a.command == 'evaluate' or not (BASELINE / 'summary.json').exists():
            evaluate(pool, records)
        if a.command == 'evaluate':
            return
        if a.command == 'train':
            if not train(pool, records, methods, a.size, a.generations, a.seconds, a.workers):
                return
        from comparison import compare
        compare(pool, records, methods)


if __name__ == '__main__':
    main()
