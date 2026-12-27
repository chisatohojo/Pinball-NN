"""Generate a separate unbounded runner. Original engine sources stay intact."""
import re
import subprocess
from phase2.native import SRC,BUILD


def extend(agent,replace,flags,objects,telemetry,post):
    agent=replace(agent,'seconds<1 || seconds>3600','seconds!=0')
    agent=replace(agent,'tick<hz*seconds && ','')
    if telemetry:
        if post:
            # The tail is a separate editing asset. No AI or launch calls after drain.
            agent=replace(agent,'    display::finish();','''    display::clockStop=tick;
    for(int tail=1;tail<=8*hz;tail++){
        pb::frame(1000.0f/hz);
        if(tail%2==0)observer::frame(t,tick+tail,0,'A');
    }
    display::finish();''')
        return agent,objects
    agent=replace(agent,'namespace cadet_ai {','#include "phase21/journal.h"\nnamespace cadet_ai {')
    agent=replace(agent,'    const int hz=120;', '    Journal journal(t);\n    const int hz=120;')
    agent=replace(agent,'        ++tick;', '        ++tick;\n        journal.step(t,tick,gate,shots,moving,presses);')
    # Count terminal mission awards only. ControlMissionComplete is also sent
    # on resets and between stages of the same mission.
    src=(SRC/'control.cpp').read_text(encoding='utf-8-sig')
    src,n=re.subn(r'int addedScore = SpecialAddScore\(\d+, true\);',
                  r'extern void award(const char*); award(__func__); \g<0>',src)
    if n!=16:raise RuntimeError(n)
    src=replace(src,'SpecialAddScore(2000000);','extern void award(const char*); award(__func__); SpecialAddScore(2000000);')
    obj=BUILD/'journal_control.o'
    cpp=obj.with_suffix('.cpp')
    cpp.write_text(src,encoding='utf8')
    subprocess.run([*flags,'-c',cpp,'-o',obj],check=True)
    return agent,[obj if p.stem=='control' else p for p in objects]
