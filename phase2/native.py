"""Separate Phase 2 executable. Use the original engine, game loop and controller."""
from pathlib import Path
import os
import subprocess as sp

from runner import prepare, GAME
from setup_ai import BASE, BUILD, ENGINE

SRC = ENGINE/'SpaceCadetPinball'
HERE = BASE/'phase2'
OUT = BASE/'out2'
EXE = BUILD/'phase2.exe'
FIELDS = 'score ticks moving shots presses ended left right deny_l deny_r held_l held_r'.split()


def build(telemetry=False, endurance=False, post=False, audit=False, alignment=False, lean=False):
    prepare()
    output = BUILD/'observe.exe' if telemetry else EXE
    sources = [Path(__file__), HERE/'gate.h', BUILD/'winmain.cpp', BASE/'agent.h']
    if telemetry:
        sources += [HERE/'observe.h', HERE/'events.cpp.in', HERE/'display.h', HERE/'events.py',BASE/'phase21/presentation.h']
    if endurance:
        output=BUILD/('marathon-end.exe' if post else 'marathon-video.exe' if telemetry else 'marathon.exe')
        sources += list((BASE/'phase21').glob('*.h'))+[BASE/'phase21/instrument.py']
    if lean:
        if not endurance or telemetry or post:raise ValueError('Lean runner is for headless endurance')
        output=BUILD/'endurance24.exe'
        sources.append(BASE/'policy.h')
    if audit:
        if not telemetry or not endurance:raise ValueError('Audit needs the replay renderer')
        sources += list((BASE/'phase22').glob('*.h'))
        output=BUILD/('cadet22-end.exe' if post else 'cadet22.exe')
    if alignment:
        if not audit:raise ValueError('Alignment needs geometry capture')
        sources+=list((BASE/'phase23').glob('*.h'))
        output=BUILD/('cadet23-end.exe' if post else 'cadet23.exe')
    if output.exists() and max(p.stat().st_mtime for p in sources) < output.stat().st_mtime:
        return output
    def replace(s, a, b):
        if s.count(a)!=1:
            raise RuntimeError(a)
        return s.replace(a,b)
    agent = (BASE/'agent.h').read_text(encoding='utf8')
    agent = replace(agent,'#pragma once','#include "phase2/gate.h"')
    agent = replace(agent,'    std::string actions;', '''    int rule;
    if (!(in>>rule) || rule<0 || rule>2) return 17;
    Gate gate(rule);''')
    agent = replace(agent,"            actions.push_back(char('0'+action));",
                    '            action = gate.filter(tick,action,held,l->CurrentAngle,r->CurrentAngle);')
    agent = replace(agent,'    out<<"ACTIONS "<<actions<<std::endl;', '    gate.report(out);')
    compiler = BUILD/'llvm/bin/clang++.exe'
    flags = [compiler,'-std=c++17','-O3','-DNDEBUG','-ffp-contract=off','-I',BASE,'-I',SRC]
    if audit:flags.append('-DPINBALL_RENDER_AUDIT')
    if alignment:flags.append('-DPINBALL_ALIGNMENT')
    libs = []
    for name in ['SDL2','SDL2_mixer']:
        package = BUILD/name/'x86_64-w64-mingw32'
        flags += ['-I',package/'include/SDL2']
        libs.append(package/'lib'/f'lib{name}.dll.a')
    objects = [BUILD/(s.stem+'.o') for s in SRC.glob('*.cpp') if s.stem!='winmain']
    if telemetry:
        agent = replace(agent,'namespace cadet_ai {','#include "phase2/observe.h"\nnamespace cadet_ai {')
        agent = replace(agent,'    std::srand(seed);','    if(watch) display::initialize(""); else observer::init();\n    std::srand(seed);')
        agent = replace(agent,'        ++tick;', '''        ++tick;
        if (!watch && (tick%2==0 || pb::game_mode!=GameModes::InGame)) observer::frame(t,tick,held,gate.trace.back());''')
        agent = replace(agent,'if (watch && tick%2==0)', 'if (watch && (tick%2==0 || pb::game_mode!=GameModes::InGame))')
        show='scene22::show(renderer)' if audit else 'display::show()'
        agent = replace(agent,'render::PresentVScreen();',f'display::present(tick,held,t); {show};')
        agent = replace(agent,'title.c_str()', '"Pinball-NN  |  Open Cadet"')
        agent=replace(agent,'    auto& out=std::cout;', '    display::finish();\n    auto& out=std::cout;')
        from phase2.events import instrument
        objects = instrument(flags,objects)
    if endurance:
        from phase21.instrument import extend
        # Both video and lean builds omit the per-tick disk journal.
        agent,objects=extend(agent,replace,flags,objects,telemetry or lean,post)
    main = replace((BUILD/'winmain.cpp').read_text(encoding='utf8'),'#include "agent.h"',agent)
    cpp = output.with_suffix('.cpp')
    cpp.write_text(main,encoding='utf8')
    sp.run([*flags,'-static',cpp,*objects,*libs,'-limm32','-o',output],check=True)
    return output


def play(rule,weights,seed,exe=EXE,trace_dir=None,seconds=3600,watch=False):
    req=' '.join(map(str,[seed,seconds,0,len(weights)//8,*weights,int(rule[1])]))
    env=dict(os.environ,SDL_VIDEODRIVER='dummy',CADET_HEADLESS='1')
    if trace_dir:
        trace_dir.mkdir(parents=True,exist_ok=True)
        if (trace_dir/'draw.txt').exists():
            env.pop('CADET_HEADLESS',None)
        env['TRACE_DIR']=str(trace_dir)
    args=[exe,'-noaudio','-sw']
    if watch:
        env=os.environ.copy()
        env.pop('CADET_HEADLESS',None)
        args.append('-watch')
    p=sp.run(args,cwd=GAME,env=env,input=req.encode(),capture_output=True,
             timeout=None if seconds==0 else (7200 if trace_dir or watch else 120),
             creationflags=sp.CREATE_NO_WINDOW)
    if watch and p.returncode==15:
        raise SystemExit(0)
    if p.returncode or b'RESULT ' not in p.stdout:
        raise RuntimeError((p.returncode,seed,p.stdout[:500],p.stderr[:500]))
    lines=p.stdout.split(b'RESULT ')[1].splitlines()
    row=dict(zip(FIELDS,map(int,lines[0].split()+lines[1].split()[1:]),strict=True),seed=seed,seconds=seconds)
    trace=lines[2].split()[1]
    if not row['shots'] or row['moving']<12 or len(trace)!=(row['ticks']+1)//2 or not (row['ended'] or row['ticks']==120*seconds):
        raise RuntimeError(row)
    return row,trace


def split(trace):
    return {name:trace.translate(bytes(((v-65)>>shift & 3)+48 for v in range(256))).decode()
            for name,shift in [('requested',2),('actions',0)]}


def verify(model, **kwargs):
    row,trace=play(model.get('rule','F0'),model['weights'],model['replay']['seed'],**kwargs)
    if (any(row[k]!=v for k,v in model['replay'].items())
            or any(model.get(k,v)!=v for k,v in split(trace).items())):
        raise RuntimeError(f"replay mismatch: {row} vs {model['replay']}")
    return row


if __name__=='__main__':
    from runner import read
    build()
    print(verify(read(BASE/'highlights/best.json')))
