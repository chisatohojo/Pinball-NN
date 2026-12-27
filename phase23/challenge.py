"""Fixed F2, independent seeds, separate files from all previous trials."""
import os
import time
import msvcrt
from runner import BASE,save,read
from phase22.challenge import run
from phase22.progress import launch

ROOT=BASE/'out23'/'seeds'
FIRST=210000
COUNT=100000
DEST=ROOT/f'{FIRST}-{COUNT}'
STATE=ROOT/'progress.json'

def main():
    ROOT.mkdir(exist_ok=True,parents=True)
    with (ROOT/'challenge.lock').open('a+b') as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        try:
            run(FIRST,COUNT,24,ROOT,lambda:launch(seeds=True,phase23=True))
        except BaseException as err:
            if STATE.exists():
                d=read(STATE)
                if d['pid']==os.getpid():
                    save(STATE,dict(d,updated=time.time(),stage='paused' if isinstance(err,KeyboardInterrupt) else 'error'))
            raise

if __name__=='__main__':main()
