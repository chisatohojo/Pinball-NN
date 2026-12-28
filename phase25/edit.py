"""Package editorial selects. Frame indices are zero-based, stop is exclusive."""
import csv
import shutil
from phase25 import BASE,MEDIA,STILLS,SHORTS,ROOT,GAME,notify,read,save
from phase25.clips import NAMES
from phase2.video import ff
from phase2.audio import effects
from phase24.movie import inspect
from phase23.render import sha

TRIO='08_compare'
CROSS='12_crossing'
FULL='13_full'
FINAL='14_ending'
# tag, source, central frame, seconds before and after
CUTS=[
    ('S01_first10M',NAMES[7],None,12,6),
    ('S02_five_million_bonus',FULL,243674,9,7),
    ('S03_mission',FULL,315743,10,7),
    ('S04_100M',FULL,319367,15,12),
    ('S05_finish',FINAL,1200,11,4),
]


def name(tag):
    return (SHORTS if tag.startswith('S') else MEDIA)/(tag+'.mp4')


def extract(tag,src,frame,left,right):
    out=name(tag)
    if out.exists():return
    a=frame-left*60
    tmp=ROOT/(tag+'.tmp.mp4')
    ff('-ss',f'{a/60:.9f}','-i',name(src),'-t',str(left+right),'-c:v','libx264','-crf','14',
       '-preset','veryfast','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-b:a','160k',
       '-movflags','+faststart',tmp)
    inspect(tmp,(left+right)*60)
    tmp.replace(out)


def copy_checked(src,dst):
    if dst.exists():
        if sha(src)!=sha(dst):raise ValueError(f'Would replace {dst}')
    else:
        tmp=dst.with_suffix('.copy')
        shutil.copyfile(src,tmp)
        if sha(tmp)!=sha(src):raise ValueError(tmp)
        tmp.replace(dst)


def compare():
    if name(TRIO).exists():return
    tags=NAMES[4:7]
    audio=ROOT/'trio.wav'
    effects(tags,audio,ROOT)
    # Keep all three playfields uncropped. The separate sources include the original HUD.
    args=[x for tag in tags for x in ['-i',name(tag)]]
    layers=''.join(f'[{i}:v]crop=840:1080:270:0,scale=640:824:flags=lanczos,setsar=1[c{i}];' for i in range(3))
    tmp=ROOT/'trio.mp4'
    ff(*args,'-i',audio,'-filter_complex',layers+'[c0][c1][c2]hstack=inputs=3,pad=1920:1080:0:128:black[v]',
        '-map','[v]','-map','3:a','-c:v','libx264','-preset','veryfast','-crf','15','-pix_fmt','yuv420p',
        '-c:a','aac','-ar','48000','-b:a','160k','-movflags','+faststart',tmp)
    inspect(tmp,3600)
    tmp.replace(name(TRIO))


def moments():
    # Read the actual rendered score change, including odd terminal ticks.
    d={}
    for tag in [*NAMES,FINAL]:
        root=ROOT/tag
        a,b=read(root/'verified.json')['spec'][1:]
        with (root/'frames.tsv').open('rb') as f:
            first,peak,action=None,(-1,0),(-1,0)
            for i,row in enumerate(f):
                if i<a:continue
                if i>=b:break
                data=row.split(b'\t')
                score=int(data[1])
                if score>peak[0]:peak=(score,i-a)
                if score>=10000000 and first is None:first=i-a
                if 3*60<i-a<min(57*60,b-a-60) and data[10].strip():
                    x,y=map(int,data[10].split()[0].split(b',')[1:])
                    # Prefer a visible ball just above a flipper during an active rally.
                    rank=50*(data[4]!=b'0')-abs(y-322)-abs(x-163)/3
                    if rank>action[0] or not action[1]:action=(rank,i-a)
        d[tag]=dict(peak=peak[0],frame=peak[1],action=action[1],first=first)
    return d


def still(src,index,tag):
    out=STILLS/(tag+'.png')
    if not out.exists():
        ff('-ss',f'{index/60:.9f}','-i',name(src),'-frames:v','1','-pix_fmt','rgb24',out)
    if not out.is_file():raise ValueError((tag,index))


def run():
    for folder in [MEDIA,STILLS,SHORTS]:folder.mkdir(exist_ok=True,parents=True)
    notify(2,'完成動画のハッシュを照合中',0,10)
    copy_checked(GAME,name(FULL))
    copy_checked(BASE/'out24/media/first-crossing-928940.mp4',name(CROSS))
    notify(2,'フリッパー3条件の同時再生映像を作成中',1,10)
    compare()
    meta=moments()
    print(meta,flush=True)
    cuts=[list(row) for row in CUTS]
    cuts[0][2]=meta[NAMES[7]]['first']
    for i,row in enumerate(cuts):
        notify(2,'短尺素材　'+row[0],i+2,10)
        extract(*row)
    notify(2,'高画質PNGを抽出中',7,10)
    images=[(tag,meta[tag]['action'],tag) for tag in NAMES]
    images.extend([(TRIO,meta['06_F1']['action'],TRIO),(NAMES[7],meta[NAMES[7]]['first']+12,'09_first10M_score'),
                   (NAMES[8],3600,'10_record65M_score'),(NAMES[9],3600,'11_record85M_score'),
                   (FULL,319365,'12_before'),(FULL,319379,'12_after'),(FULL,331406,'13_highscore'),
                   (FULL,243686,'13_bonus'),(FINAL,1250,'14_gameover')])
    for src,index,tag in images:still(src,index,tag)
    save(ROOT/'edit.json',dict(moments=meta,cuts=cuts,images=images))
    notify(2,'映像と静止画を保存しました',10,10)


if __name__=='__main__':run()
