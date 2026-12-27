"""Build a private Windows runner for the SpaceCadetPinball 2.1.0 API."""
import os
import shutil
import subprocess as sp
import tempfile
import urllib.request
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
BUILD = BASE / 'build'
ENGINE = BUILD / 'engine'
EXE = ENGINE / 'bin' / 'Release' / 'SpaceCadetPinball.exe'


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


def cmake():
    found = shutil.which('cmake')
    if found:
        return found
    vswhere = Path(os.environ.get('ProgramFiles(x86)', 'C:/Program Files (x86)')) / 'Microsoft Visual Studio/Installer/vswhere.exe'
    if vswhere.exists():
        paths = sp.check_output([vswhere, '-latest', '-products', '*', '-utf8', '-find',
                                 r'Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe'], encoding='utf-8')
        if paths.strip():
            return paths.splitlines()[0]
    raise SystemExit('CMake not found. Install Visual Studio C++ Desktop workload including CMake.')


def integrate(source):
    if '#include "agent.h"' in source:
        return source
    changes = [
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
    tool = cmake()
    install('https://codeload.github.com/k4zmu2a/SpaceCadetPinball/zip/refs/tags/Release_2.1.0', ENGINE)
    for name, ver, project in [('SDL2', '2.30.11', 'SDL'), ('SDL2_mixer', '2.8.0', 'SDL_mixer')]:
        install(f'https://github.com/libsdl-org/{project}/releases/download/release-{ver}/{name}-devel-{ver}-VC.zip',
                ENGINE / 'Libs' / name)
    src = ENGINE / 'SpaceCadetPinball'
    for name in ('agent.h', 'policy.h'):
        shutil.copyfile(BASE / name, src / name)
    main = src / 'winmain.cpp'
    main.write_text(integrate(main.read_text(encoding='utf-8-sig')), encoding='utf-8-sig')
    target = BUILD / 'cmake'
    sp.run([tool, '-S', ENGINE, '-B', target, '-A', 'x64', '-DCMAKE_POLICY_VERSION_MINIMUM=3.5',
            '-DCMAKE_CXX_FLAGS=/utf-8 /EHsc /DNOMINMAX'], check=True)
    sp.run([tool, '--build', target, '--config', 'Release', '--parallel', '4'], check=True)
    if not EXE.is_file():
        raise SystemExit('Missing runner: ' + str(EXE))


if __name__ == '__main__':
    build()
