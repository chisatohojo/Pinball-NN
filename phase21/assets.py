"""Editing assets based on the verified replay only."""
import csv
import shutil
from phase21.render import BASE,OUT,MEDIA,FAST,read,ff,build
from phase21.trial import RESULT
from phase2.release import prepare_catalogue,restore_inputs


def plot(summary):
    with (RESULT/'scores.csv').open() as f:
        pts=[(int(r['tick']),int(r['score'])) for r in csv.DictReader(f)]
    end=summary['replay']['ticks']
    x=lambda tick:80+944*tick/end
    y=lambda score:318-280*score/70000000
    chart=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1060 370" font-family="Yu Gothic UI, sans-serif" font-size="15" fill="#c8d7ec">',
           '<title>F2の得点推移（横軸はゲーム内の分、縦軸は万点）</title><rect width="1060" height="370" fill="#101927"/>']
    for i in range(8):
        py=y(i*10000000)
        chart.append(f'<path d="M80 {py}H1024" stroke="#2b3a50"/><text x="68" y="{py+5}" text-anchor="end">{i*1000:,}万</text>')
    for i in range(0,65,10):
        px=x(i*7200)
        chart.append(f'<text x="{px:.1f}" y="347" text-anchor="middle">{i}分</text>')
    for b in summary['balls']:
        px=x(b['begin'])
        chart.append(f'<path d="M{px:.1f} 36V318" stroke="#728ba7" stroke-dasharray="3 5"/><text x="{px+6:.1f}" y="23">第{b["number"]}球</text>')
    path='M80 318'+''.join(f'H{x(t):.2f}V{y(v):.2f}' for t,v in pts)
    chart.append(f'<path d="{path}" stroke="#5adfc7" stroke-width="2.5" stroke-linejoin="round" fill="none"/>')
    for m in summary['goals']:
        chart.append(f'<circle r="5" cx="{x(m["tick"]):.2f}" cy="{y(m["score"]):.2f}" fill="#ffd68a"><title>{m["time"]}　{m["score"]:,}点</title></circle>')
    chart.append('</svg>')
    (RESULT/'curve.svg').write_text('\n'.join(chart),encoding='utf8')
    shutil.copyfile(RESULT/'curve.svg',OUT/'curve.svg')


def stills(s):
    dest=OUT/'images'
    dest.mkdir(exist_ok=True)
    n=s['decisions']
    for style,i,key in [(1,215999,'before'),(2,215999,'after'),(2,n-1,'record'),(2,n-8,'drain'),(2,4500,'play')]:
        src=OUT/f'check{style}'/f'{i}.bgra'
        ff('-f','rawvideo','-pixel_format','bgra','-video_size','600x416','-i',src,
           '-vf','scale=2400:1664:flags=neighbor,format=rgb24','-frames:v','1',dest/(key+'.png'))
    ff('-i',dest/'before.png','-i',dest/'after.png','-filter_complex',
       '[0:v][1:v]hstack=inputs=2','-frames:v','1',dest/'comparison.png')
    # The publication copy is small enough to inspect without downloading the full film.
    ff('-i',dest/'comparison.png','-vf','scale=1200:416:flags=neighbor','-frames:v','1',RESULT/'comparison.png')
    ff('-i',dest/'record.png','-vf','scale=1558:1080:flags=lanczos,pad=1920:1080:180:0',
       '-frames:v','1',dest/'record-1080.png')
    if not (BASE/'out2/png/table.png').exists():prepare_catalogue()
    for item in ('table','ball','left','right'):
        shutil.copyfile(BASE/'out2/png'/f'{item}.png',dest/f'{item}.png')
    plot(s)


def compare():
    # Preserve the paired Phase 2.0 reference, including its original sound.
    src=BASE/'out2/media/limits-sfx.mp4'
    if not src.exists():
        from phase2 import clips
        build()
        folder=restore_inputs()
        exe=clips.prepare_video()
        tags=[]
        for r in ('F0','F1','F2'):
            m=read(folder/r/'cem8/before/1129.json')
            tags.append('action-'+r)
            clips.render(exe,tags[-1],m,1080,2280,True,[1560],cpu=True)
        clips.compare('limits',tags,['F0   制限なし','F1   120 ms 制限','F2   完全復帰まで待機'],
                      '同一モデル・同一開始条件での比較')
    shutil.copyfile(src,MEDIA/'limits.mp4')


def milestones(s,on_step):
    for i,m in enumerate(s['goals'],1):
        name=f'{i*10}m'
        on_step(f'{i*1000:,}万点到達シーン　{i} / {len(s["goals"])}')
        # Frame zero contains ticks 1 and 2. Place the first frame showing the
        # crossing at 12 seconds, even when the score changed on an odd tick.
        first=(m['tick']-1)//2
        args=['-ss',f'{(first-720)/60:.8f}','-i',MEDIA/'full.mp4']
        dst=MEDIA/(name+'.mp4')
        if not dst.exists():
            tmp=dst.with_suffix('.tmp.mp4')
            ff(*args,'-t','20','-c:v','libx264','-threads','8','-crf','14','-preset','veryfast',
               '-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart',tmp)
            tmp.replace(dst)
        ff('-ss','12','-i',dst,'-frames:v','1',OUT/'images'/(name+'.png'))


if __name__=='__main__':
    stills(read(RESULT/'summary.json'))
    compare()
