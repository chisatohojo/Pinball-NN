import subprocess as sp
from phase2.native import SRC,HERE,BUILD


def instrument(flags,objects):
    original=(SRC/'loader.cpp').read_text(encoding='utf-8-sig')
    marker='Sound::PlaySound(sound_list[soundIndex].WavePtr'
    assert original.count(marker)==1
    generated=BUILD/'observer_loader.cpp'
    generated.write_text(original.replace(marker,(HERE/'events.cpp.in').read_text()+marker),encoding='utf8')
    obj=generated.with_suffix('.o')
    sp.run([*flags,'-c',generated,'-o',obj],check=True)
    return [obj if p.stem=='loader' else p for p in objects]
