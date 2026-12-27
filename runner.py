"""Isolated Windows episodes and portable JSON replay bundles."""
import hashlib
import json
import math
import os
import subprocess
import time

from setup_ai import BASE, BUILD, EXE, build

RUNS = BASE / 'runs'
GAME = BASE / 'data'
REFERENCE = BASE / 'reference' / 'best.json'
LIMIT = 3600
TARGETS = (3_000_000, 5_000_000, 7_500_000, 10_000_000)
ENGINE_INFO = {}


def prepare():
    if not (GAME / 'PINBALL.DAT').is_file() or (GAME / 'CADET.DAT').exists():
        raise RuntimeError('Expected only Open Cadet in data/')
    # loader.cpp uses the WAV lengths for timers even with -noaudio.
    digest = hashlib.sha256()
    for wav in sorted(GAME.glob('*.wav')):
        digest.update(wav.name.encode())
        digest.update(wav.read_bytes())
    if digest.hexdigest() != 'e2d30adafe064dbd2af28e12b245ef1a502a0eff9ae20194df23b6ddc3d10fd8':
        raise RuntimeError('Open Cadet WAV data changed. Restore the original data/ files.')
    RUNS.mkdir(exist_ok=True)
    if (not EXE.exists() or any((BASE / name).stat().st_mtime > EXE.stat().st_mtime
                                for name in ('agent.h', 'policy.h', 'setup_ai.py'))
            or not all((BUILD / name).exists() for name in ('SDL2.dll', 'SDL2_mixer.dll'))):
        build()
    ENGINE_INFO.update({p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                        (EXE, GAME / 'PINBALL.DAT', BUILD / 'SDL2.dll', BUILD / 'SDL2_mixer.dll')})


def save(path, value):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')
    for attempt in range(10):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(.02)


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def game(weights, seed, seconds=LIMIT, watch=False, random_actions=False):
    hidden = len(weights) // 8
    if hidden not in (8, 16, 32) or len(weights) != 8 * hidden + 1 or not all(map(math.isfinite, weights)):
        raise ValueError('Invalid policy')
    request = ' '.join(map(str, [seed, seconds, int(random_actions), hidden, *weights]))
    env = os.environ.copy()
    env.pop('CADET_HEADLESS', None)
    if not watch:
        env.update(SDL_VIDEODRIVER='dummy', CADET_HEADLESS='1')
    cmd = [EXE, '-noaudio', '-sw'] + (['-watch'] if watch else [])
    proc = subprocess.run(cmd, cwd=GAME, env=env, input=request.encode('ascii'),
                          capture_output=True, timeout=seconds+120 if watch else 120,
                          creationflags=subprocess.CREATE_NO_WINDOW)
    if watch and proc.returncode == 15:
        raise SystemExit('Playback stopped.')
    try:
        if proc.returncode:
            raise ValueError('Nonzero exit')
        output = proc.stdout.split(b'RESULT ')[1].splitlines()
        score, ticks, moving, shots, presses, ended = map(int, output[0].split())
        actions = output[1].split(b'ACTIONS ')[1].decode('ascii')
        if shots == 0 or moving < 12 or len(actions) != (ticks+1)//2 or not (ended or ticks == seconds*120):
            raise ValueError('Incomplete game or launch failed')
    except (ValueError, IndexError) as exc:
        raise RuntimeError(f'Runner exit {proc.returncode}, seed {seed}: {proc.stdout[:600]!r} {proc.stderr[:400]!r}') from exc
    row = dict(score=score, seed=seed, seconds=seconds, ticks=ticks, moving=moving,
               shots=shots, presses=presses, ended=ended)
    return row, actions


def bundle(weights, row, actions, method, generation, member):
    return dict(method=method, generation=generation, member=member, hidden=len(weights)//8,
                weights=weights, seconds=row['seconds'], replay=row, actions=actions,
                engine=ENGINE_INFO, physics_hz=120, decision_hz=60)


def verify(model, watch=False):
    expected = model['replay']
    row, actions = game(model['weights'], expected['seed'], expected['seconds'], watch=watch)
    print(f"Recorded {expected['score']:,} / played {row['score']:,} / {row['ticks']/120:.2f}s", flush=True)
    if row != expected or actions != model.get('actions', actions):
        raise RuntimeError('Replay differs. Check engine build, data and platform.')
    return row
