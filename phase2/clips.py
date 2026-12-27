"""Synchronized comparison shots. Captions are outside the engine display."""
from runner import BASE, read, save
from phase2.native import verify
from phase2.video import MEDIA, OUT, ROOT, ff, prepare_video, render
from phase2.audio import mux

def caption(label,x,y,size):
    return (r"drawtext=fontfile='C\:/Windows/Fonts/meiryo.ttc':text='"+label+
            f"':fontcolor=white:fontsize={size}:x={x}-text_w/2:y={y}")


def compare(name,tags,labels,title):
    final=MEDIA/f'{name}-silent.mp4'
    if not final.exists():
        args=[]
        filters=[]
        inputs=[]
        for i,tag in enumerate(tags):
            args.extend(['-i',MEDIA/(tag+'-silent.mp4')])
            if len(tags)==2:
                filters.append(f'[{i}:v]crop=1558:1080:180:0,scale=960:666:flags=lanczos,setsar=1[v{i}]')
            else:
                # Board and the original button/time/score region under it.
                filters += [f'[{i}:v]split=2[p{i}][q{i}]',
                            f'[p{i}]crop=948:1080:180:0,scale=640:728,setsar=1[b{i}]',
                            f'[q{i}]crop=480:374:1204:204,scale=230:180,setsar=1,pad=640:180:204:0:black[s{i}]',
                            f'[b{i}][s{i}]vstack[v{i}]']
            inputs.append(f'[v{i}]')
        y=115 if len(tags)==2 else 36
        header=['pad=1920:1080:0:'+('212' if len(tags)==2 else '100')+':black']
        for i,label in enumerate(labels):
            header.append(caption(label,int((i+.5)*1920/len(tags)),y,39 if len(tags)==2 else 32))
        header.append(caption(title,960,956 if len(tags)==2 else 1028,32 if len(tags)==2 else 25))
        filters.append(''.join(inputs)+f'hstack=inputs={len(tags)},'+','.join(header)+'[output]')
        temp=final.with_suffix('.tmp.mp4')
        ff(*args,'-filter_complex_threads','4','-filter_complex',';'.join(filters),
           '-map','[output]','-an','-c:v','libx264','-threads','5','-preset','veryfast','-crf','15',
           '-pix_fmt','yuv420p','-movflags','+faststart',temp)
        temp.replace(final)
    ff('-ss','8','-i',final,'-frames:v','1',MEDIA/(name+'.png'))
    mux(name,tags)


def main():
    exe=prepare_video()
    def excerpt(tag,model,start,correct=True,length=1200):
        render(exe,tag,model,start,start+length,correct,[start+480],cpu=True)
    old=read(BASE/'highlights/best.json')
    for rule in ['F1','F2']:
        first=read(ROOT/rule/'first-10m.json')
        tag=rule+'-10m'
        folder=OUT/'trace'/tag
        folder.mkdir(exist_ok=True,parents=True)
        if not (folder/'frames.tsv').exists():
            verify(first,exe=exe,trace_dir=folder)
        with (folder/'frames.tsv').open(encoding='utf-8') as f:
            goal=next(i for i,l in enumerate(f) if int(l.split('\t')[1])>=10000000)
        start=max(0,goal-15*60)
        render(exe,tag,first,start,min(goal+8*60,len(first['actions'])),True,[goal],cpu=True)
        save(folder/'moment.json',dict(frame=goal,seconds=goal/60))
        ff('-ss',str((goal-start)/60),'-i',MEDIA/(tag+'-silent.mp4'),'-frames:v','1',MEDIA/(tag+'.png'))
        mux(tag)
    excerpt('original',old,29520,False)
    excerpt('corrected',old,29520)
    compare('display',['original','corrected'],['修正前','表示修正後'],'同じプレイの同じ時刻を比較')
    for r in ['F0','F1','F2']:
        excerpt('action-'+r,read(ROOT/r/'cem8/before/1129.json'),1080)
    compare('limits',['action-F0','action-F1','action-F2'],['F0   制限なし','F1   120 ms 制限','F2   完全復帰まで待機'],
            '同一モデル・同一開始条件での比較')
    for r,method,seed in [('F1','ga8',50010),('F2','cem32',50001)]:
        tags=[]
        for stage in ['before','after100']:
            tag=r+'-'+stage
            tags.append(tag)
            excerpt(tag,read(ROOT/r/method/stage/f'{seed}.json'),600)
        compare('training-'+r,tags,['追加学習前','100世代終了時の最高個体'],
                '120 ms 制限' if r=='F1' else '完全復帰制限')


if __name__=='__main__':
    main()
