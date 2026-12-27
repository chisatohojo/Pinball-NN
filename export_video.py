"""Render a stored NN policy offline and publish the movie only after exact verification."""
import argparse
import csv
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

from runner import RUNS, read, prepare
from setup_ai import BASE, BUILD, ENGINE

VIDEO = BUILD / 'video'
CAPTURE = BUILD / 'capture.exe'


def renderer():
    prepare()
    VIDEO.mkdir(exist_ok=True)
    encoders = list(VIDEO.glob('imageio_ffmpeg/binaries/ffmpeg*.exe'))
    if not encoders:
        sp.run([sys.executable, '-m', 'pip', 'install', '--target', VIDEO, '--no-deps',
                'imageio-ffmpeg==0.6.0'], check=True)
        encoders = list(VIDEO.glob('imageio_ffmpeg/binaries/ffmpeg*.exe'))
    sources = [BASE/'agent.h', BASE/'capture.h', BUILD/'winmain.cpp', Path(__file__)]
    if CAPTURE.exists() and CAPTURE.stat().st_mtime >= max(p.stat().st_mtime for p in sources):
        return encoders[0]
    agent = (BASE/'agent.h').read_text(encoding='utf-8').replace('#pragma once', '#include "capture.h"')
    agent = agent.replace('    while (tick<hz', '''    capture::Movie movie;
    if (!movie.open()) return 21;
    while (tick<hz''')
    agent = agent.replace('        ++tick;', '''        ++tick;
        if (tick%2==0 && !movie.frame(tick,t->CurScore,held)) return 22;''')
    # Game over can award points on the odd 120 Hz tick between two video frames.
    agent = agent.replace('    auto& out=', '''    if (tick%2 && !movie.frame(tick,t->CurScore,held)) return 22;
    if (!movie.finish()) return 23;
    auto& out=''')
    main = (BUILD/'winmain.cpp').read_text(encoding='utf-8').replace('#include "agent.h"',agent)
    (VIDEO/'main.cpp').write_text(main,encoding='utf-8')
    compiler = BUILD/'llvm/bin/clang++.exe'
    packages = [BUILD/n/'x86_64-w64-mingw32' for n in ['SDL2','SDL2_mixer']]
    objects = [BUILD/(s.stem+'.o') for s in (ENGINE/'SpaceCadetPinball').glob('*.cpp') if s.name!='winmain.cpp']
    sp.run([compiler,'-std=c++17','-O3','-DNDEBUG','-ffp-contract=off','-I',BASE,
            '-I',ENGINE/'SpaceCadetPinball','-I',packages[0]/'include/SDL2','-I',packages[1]/'include/SDL2',
            '-static',VIDEO/'main.cpp',*objects,packages[0]/'lib/libSDL2.dll.a',
            packages[1]/'lib/libSDL2_mixer.dll.a','-limm32','-lgdi32','-o',CAPTURE],check=True)
    return encoders[0]


def export(path):
    model = read(path)
    row = model['replay']
    encoder = renderer()
    release = RUNS/'movies'
    release.mkdir(exist_ok=True)
    stem = f"{model['method']}-g{model['generation']}-{row['seed']}-{row['score']}"
    if Path(stem).name!=stem:
        raise ValueError('Invalid label')
    env = dict(os.environ, SDL_VIDEODRIVER='dummy', MOVIE_SEED=f"SEED   {row['seed']}",
               MOVIE_LABEL=f"{model['method'].upper()}    /    GEN {model['generation']}")
    env.pop('CADET_HEADLESS',None)
    request = ' '.join(map(str,[row['seed'],row['seconds'],0,model['hidden'],*model['weights']]))
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        work = Path(tmp)
        shutil.copyfile(encoder,work/'encoder.exe')
        shutil.copyfile(BASE/'data/PINBALL.DAT',work/'PINBALL.DAT')
        for wav in (BASE/'data').glob('*.wav'):
            shutil.copyfile(wav,work/wav.name)
        print('Rendering',stem,flush=True)
        result = sp.run([CAPTURE,'-noaudio','-sw'],cwd=work,env=env,input=request.encode(),
                        stdout=sp.PIPE,check=True)
        out = result.stdout.split(b'RESULT ')[1].splitlines()
        values = list(map(int,out[0].split()))
        if (values != [row[k] for k in ['score','ticks','moving','shots','presses','ended']]
                or out[1].split()[1].decode()!=model['actions']):
            raise RuntimeError(f'Replay diverged: {values}, expected {row}')
        with (work/'timeline.csv').open() as stream:
            timeline = csv.DictReader(stream)
            frame = None
            for i, frame in enumerate(timeline):
                if (int(frame['frame']) != i or i >= len(model['actions']) or
                        int(frame['left']) + 2*int(frame['right']) != int(model['actions'][i])):
                    raise RuntimeError(f'Incorrect NN display on frame {i}')
            if (frame is None or int(frame['score']) != row['score'] or int(frame['tick']) != row['ticks']
                    or int(frame['frame'])+1 != len(model['actions'])):
                raise RuntimeError('Missing final score frame')
        for name,ext in [('timeline.csv','.csv'),('replay.mp4','.mp4')]:
            (work/name).replace(release/(stem+ext))
        print('Verified',release/(stem+'.mp4'),flush=True)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('model',type=Path,nargs='?',default=BASE/'highlights/first-10m.json')
    export(p.parse_args().model)
