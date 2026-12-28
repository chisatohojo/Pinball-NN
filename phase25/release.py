"""Prepare or check a local editorial kit. Does not start a training or evaluation run."""
import csv
import ctypes
import msvcrt
import re
import struct
import subprocess
from pathlib import Path

from phase25 import BASE,ROOT,KIT,STATE,TITLE,DOC,sys,os,notify,get,GAME
from phase25.package import package,rel,sha,inspect
from phase2.video import FF


def verify():
    contents=(KIT/'SHA256SUMS.txt').read_text(encoding='utf8').splitlines()
    files={p for p in KIT.rglob('*') if p.is_file() and p!=KIT/'SHA256SUMS.txt'}
    for line in contents:
        digest,path=line.split('  ',1)
        p=KIT/path
        files.remove(p)
        if sha(p)!=digest:raise ValueError(path)
    if files:raise ValueError(files)
    page=(KIT/'index.html').read_text(encoding='utf8')
    for link in re.findall(r'(?:href|src)="([^"]+)"',page):
        if link.startswith('#') and f'id="{link[1:]}"' in page:continue
        if not (KIT/link).is_file():raise ValueError(link)
    subprocess.run(['node','--check'],input=page.split('<script>')[1].split('</script>')[0].encode(),check=True)
    with (DOC/'catalog.csv').open(encoding='utf-8-sig') as f:catalog=list(csv.reader(f))[1:]
    seen=set()
    for _,path,_,size,frames,_,_ in catalog:
        if path in seen:raise ValueError(path)
        seen.add(path)
        p=KIT/path
        if frames:
            inspect(p,int(frames))
            if path not in page:raise ValueError(path)
            import av
            with av.open(str(p)) as f:
                a=f.streams.audio[0]
                if a.rate!=48000 or a.channels!=1:raise ValueError(path)
                if f.streams.video[0].start_time!=0 or a.start_time!=0:raise ValueError(path)
        else:
            with p.open('rb') as f:
                if struct.unpack('>II',f.read(24)[16:24])!=tuple(map(int,size.split('x'))):raise ValueError(path)
    if seen!={rel(p) for p in KIT.rglob('*') if p.suffix in ('.mp4','.png')}:raise ValueError('Unlisted media')
    if sha(KIT/'01_video/13_full.mp4')!=sha(GAME):raise ValueError('Master differs')
    print('Verified',len(contents),'checksums and',len(seen),'assets')


def launch():
    if ctypes.windll.user32.FindWindowW(None,TITLE):return
    exe=Path(sys.executable).with_name('pythonw.exe')
    subprocess.Popen([exe if exe.exists() else sys.executable,BASE/'monitor.py','--phase25'],
                     cwd=BASE,creationflags=subprocess.CREATE_NO_WINDOW)


def main(action):
    if action=='preview':
        os.startfile(KIT/'index.html')
        return
    if action=='verify':
        verify()
        return
    ROOT.mkdir(exist_ok=True)
    with (ROOT/'prepare.lock').open('a+b') as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        try:
            launch()
            if action=='prepare':
                from phase25 import check,motion,clips,edit
                if not FF.exists():raise FileNotFoundError(FF)
                check.scan()
                motion.classify()
                clips.run()
                edit.run()
            package()
            notify(3,'フォルダ全体と素材一覧を照合中',21,22)
            verify()
            notify(3,'編集用素材の準備と検査が完了しました',22,22,'complete')
        except BaseException as err:
            state=get(STATE)
            notify(state.get('stage',0),str(err)[:64],state.get('n',0),state.get('total',1),'error')
            raise


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('action',nargs='?',choices=['prepare','preview','verify','package'],default='prepare')
    main(p.parse_args().action)
