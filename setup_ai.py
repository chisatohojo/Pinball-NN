"""Build a private Windows runner for the SpaceCadetPinball 2.1.0 API."""
import os
from concurrent.futures import ThreadPoolExecutor
import shutil
import subprocess as sp
import tempfile
import urllib.request
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
BUILD = BASE / 'build'
ENGINE = BUILD / 'engine'
EXE = BUILD / 'SpaceCadetPinball.exe'


def install(url, dest):
    if dest.exists():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    print("Downloading", url, flush=True)
    with tempfile.TemporaryDirectory(dir=BUILD) as td:
        archive = Path(td) / 'download.zip'
        with urllib.request.urlopen(url, timeout=90) as response, archive.open('wb') as f:
            shutil.copyfileobj(response, f)
        unpack = Path(td) / 'unpack'
        with zipfile.ZipFile(archive) as z:
            z.extractall(unpack)
        root, = unpack.iterdir()
        root.rename(dest)


def integrate(source):
    changes = [
        ('SDL_INIT_TIMER | SDL_INIT_AUDIO | SDL_INIT_VIDEO |\n\t\tSDL_INIT_EVENTS | SDL_INIT_JOYSTICK | SDL_INIT_GAMECONTROLLER',
         'SDL_INIT_TIMER | SDL_INIT_VIDEO | SDL_INIT_EVENTS'),
        ('options::InitPrimary();', 'options::InitPrimary();\n\t\tio.IniFilename = nullptr;'),
        ('#include "font_selection.h"', '#include "font_selection.h"\n#include "agent.h"'),
        ('auto prefPath = SDL_GetPrefPath("", "SpaceCadetPinball");', 'auto prefPath = SDL_strdup("./");'),
        ('options::InitSecondary();', 'options::InitSecondary();\n\t\tOptions.Players = 1;\n\t\tOptions.FullScreen = false;'),
        ('SDL_ShowWindow(window);', 'if (strstr(lpCmdLine, "-watch")) SDL_ShowWindow(window);'),
    ]
    for old, new in changes:
        if source.count(old) != 1:
            raise ValueError('Unexpected upstream release near ' + old)
        source = source.replace(old, new)
    start = source.index('if (strstr(lpCmdLine, "-demo"))')
    end = source.index('options::uninit();', start)
    return source[:start] + 'return_value = cadet_ai::play(window, renderer, strstr(lpCmdLine, "-watch") != nullptr);\n\n\t\t' + source[end:]


def build():
    if os.name != 'nt':
        raise SystemExit('The automatic build targets Windows x64.')
    install('https://codeload.github.com/k4zmu2a/SpaceCadetPinball/zip/refs/tags/Release_2.1.0', ENGINE)
    install('https://github.com/mstorsjo/llvm-mingw/releases/download/20250114/llvm-mingw-20250114-ucrt-x86_64.zip',
            BUILD / 'llvm')
    compiler = BUILD / 'llvm/bin/clang++.exe'
    src = ENGINE / 'SpaceCadetPinball'
    flags = [compiler, '-std=c++17', '-O3', '-DNDEBUG', '-ffp-contract=off', '-I', BASE, '-I', src]
    libs = []
    for name, ver, project in [('SDL2', '2.30.11', 'SDL'), ('SDL2_mixer', '2.8.0', 'SDL_mixer')]:
        install(f'https://github.com/libsdl-org/{project}/releases/download/release-{ver}/{name}-devel-{ver}-mingw.zip',
                BUILD / name)
        package = BUILD / name / 'x86_64-w64-mingw32'
        flags.extend(['-I', package / 'include/SDL2'])
        libs.append(package / 'lib' / f'lib{name}.dll.a')
        shutil.copyfile(package / 'bin' / f'{name}.dll', BUILD / f'{name}.dll')

    # Generate wrappers outside the unmodified release. Skip only the drawing pass.
    main = integrate((src / 'winmain.cpp').read_text(encoding='utf-8-sig'))
    (BUILD / 'winmain.cpp').write_text(main, encoding='utf-8')
    render = (src / 'render.cpp').read_text(encoding='utf-8-sig')
    marker = 'void render::update()\n{'
    if render.count(marker) != 1:
        raise ValueError('Unexpected render::update definition')
    render = render.replace(marker, marker + '\n\tif (SDL_getenv("CADET_HEADLESS")) return;')
    (BUILD / 'render.cpp').write_text(render, encoding='utf-8')

    pch = BUILD / 'engine.pch'
    if not pch.exists() or Path(__file__).stat().st_mtime > pch.stat().st_mtime:
        sp.run([*flags, '-x', 'c++-header', src / 'pch.h', '-o', pch], check=True)

    def compile_object(source):
        if source.name in ('winmain.cpp', 'render.cpp'):
            source = BUILD / source.name
        obj = BUILD / (source.stem + '.o')
        if not obj.exists() or obj.stat().st_mtime < max(pch.stat().st_mtime, source.stat().st_mtime):
            extra = [] if source.name.startswith('imgui') else ['-include-pch', pch]
            sp.run([*flags, *extra, '-c', source, '-o', obj], check=True)
        return obj

    with ThreadPoolExecutor(min(12, os.cpu_count() or 1)) as pool:
        objects = list(pool.map(compile_object, sorted(src.glob('*.cpp'))))
    sp.run([compiler, '-static', *objects, *libs, '-limm32', '-o', EXE], check=True)
    print('Built', EXE)


if __name__ == '__main__':
    build()
