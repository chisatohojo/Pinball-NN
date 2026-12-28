"""Read-only Japanese training dashboard. No dependencies beyond Tk."""
import csv
import time
import tkinter as tk
from evolution import STATUS
from runner import RUNS, read

BG, FG, DIM = '#101625', '#f5f7fb', '#a6b6ce'
COLORS = ['#40dfbc','#f8ad56','#7caaff','#ec83c4']
LABEL = dict(cem8='CEM   8',cem16='CEM 16',cem32='CEM 32',ga8='GA     8')
STATES = dict(running='学習中',complete='学習完了',paused='一時停止',interrupted='中断')


def duration(seconds):
    m,s = divmod(round(seconds),60)
    return f'{m//60:02}:{m%60:02}:{s:02}'


def phase1_monitor():
    root = tk.Tk()
    root.title('Pinball-NN   /   学習モニター')
    root.resizable(False,False)
    canvas = tk.Canvas(root, width=1020, height=642, bg=BG, highlightthickness=0)
    canvas.pack()

    def label(x,y,value,size=12,color=FG,anchor='w',bold=False):
        canvas.create_text(x,y,text=value,anchor=anchor,fill=color,
                           font=('Yu Gothic UI',size,'bold' if bold else 'normal'))

    def draw():
        canvas.delete('all')
        label(32,32,'PINBALL  /  NN     学習モニター',16,FG,bold=True)
        if not STATUS.exists():
            label(32,100,'学習開始待ち   •   01_train.cmd を実行してください')
            return
        p = read(STATUS)
        states = p['methods']
        target = p['target']
        done = sum(s['generation'] for s in states.values())
        total = target * len(states)
        elapsed = sum(s['elapsed'] for s in states.values())
        remaining = elapsed/max(1,done)*max(0,total-done)
        status = STATES[p['status']]
        if p['status']=='running' and time.time()-p['updated']>45:
            status = '更新待ち'
        label(986,32,f"{status}    {p['workers']} 並列    {p['size']} 個体    {done/total:.1%}    残り約 {duration(remaining)}",12,DIM,'e')
        canvas.create_rectangle(32,59,988,64,fill='#293246',width=0)
        canvas.create_rectangle(32,59,32+956*min(1,done/total),64,fill=COLORS[0],width=0)
        high = read(RUNS/'record.json')
        row = high['replay']
        label(32,100,'最高得点',13,DIM)
        label(130,98,f"{row['score']:,}",25,COLORS[0],bold=True)
        label(985,100,f"{high['method']}    第 {high['generation']} 世代    seed {row['seed']}    生存 {duration(row['ticks']/120)}",13,FG,'e')
        label(32,138,'達成目標   ' + '     '.join(f"{v}万点 {'達成' if row['score']>=v*10000 else '未達'}" for v in (300,500,750,1000)),12,DIM)
        xs = [32,217,359,498,638,772,890,988]
        for i,title in enumerate(['方式','世代','累計最高','世代最高','平均','中央値','平均生存','試合/秒']):
            label(xs[i],181,title,11,DIM,'e' if i else 'w')
        top = max(10, (row['score']+1999999)//2000000*2)
        for i in range(6):
            y=582-42*i
            canvas.create_line(92,y,988,y,fill='#293246')
            label(80,y,f'{top*i/5:g}M',10,DIM,'e')
        label(32,339,'最高得点の推移  （累計）',12)
        for i in range(6):
            label(92+896*i/5,606,f'{round(target*i/5)}',10,DIM,'center')
        label(988,625,'世代',10,DIM,'e')
        for i,(name,state) in enumerate(states.items()):
            y=212+i*31
            label(32,y,LABEL[name],13,COLORS[i],bold=True)
            s = state['latest']
            if not s:
                continue
            values = [f"{state['generation']} / {target}", f"{s['best']:,}",f"{s['maximum']:,}",
                      f"{s['mean']:,.0f}", f"{s['median']:,.0f}",duration(s['mean_seconds']),f"{s['games_per_second']:.1f}"]
            for x,v in zip(xs[1:],values):
                label(x,y,v,12,FG,'e')
            with (RUNS/name/'generations.csv').open(encoding='utf-8') as f:
                points=[92,582]
                for r in csv.DictReader(f):
                    if not r.get('best') or int(r['generation'])>state['generation']:
                        break
                    x=92+896*int(r['generation'])/target
                    points.extend([x,points[-1],x,582-210*int(r['best'])/(top*1e6)])
                if len(points)>2:
                    canvas.create_line(*points, fill=COLORS[i], width=2)
    def refresh():
        try:
            draw()
        except (OSError,ValueError,KeyError):
            label(32,625,'記録を再読み込みしています',10,DIM)
        root.after(1000,refresh)
    refresh()
    root.mainloop()


def phase2_monitor():
    from phase2.progress import snapshot, System, JST, datetime
    system=System()
    root=tk.Tk()
    root.title('Pinball-NN    /    Phase 2.0  実験モニター')
    root.configure(bg=BG)
    w,h=1120,815
    scale=min(1,(root.winfo_screenwidth()-50)/w,(root.winfo_screenheight()-100)/h)
    canvas=tk.Canvas(root,width=int(w*scale),height=int(h*scale),bg=BG,highlightthickness=0)
    canvas.pack()
    def label(x,y,s,size=15,col=FG,anchor='w',bold=False):
        canvas.create_text(x,y,text=s,fill=col,anchor=anchor,
                           font=('Yu Gothic UI',-round(size*scale),'bold' if bold else 'normal'))
    def bar(x,y,width,n,total,col):
        ratio=min(1,n/max(1,total))
        canvas.create_rectangle(x,y-4,x+width,y+4,fill='#273451',width=0)
        canvas.create_rectangle(x,y-4,x+width*ratio,y+4,fill=col,width=0)
    def meter(x,y,title,n,total,col,est=False):
        label(x,y,title,15,col,bold=True)
        bar(x+142,y,182,n,total,col)
        label(x+515,y,f"{'約 ' if est else ''}{n:,} / {total:,}    {n/max(1,total):.2%}",14,FG,'e')
    names=dict(running='学習中',paused='一時停止',interrupted='中断',complete='完了',resuming='再開中',
               evaluating='評価中',error='異常停止',waiting='待機中',rendering='動画生成中',stalled='更新停止')
    def draw(d):
        canvas.delete('all')
        p=d['parts'];v=d['video'];n=d['count']
        status=names[d['status']]
        if v.get('status') in ('rendering','error'):status+='  /  '+names[v['status']]
        label(24,30,'PINBALL  /  NN     2.0',24,FG,bold=True)
        label(268,30,status,18,COLORS[1] if '停止' in status else COLORS[0],bold=True)
        label(1092,30,f"{system.read()}      {d['workers']} 並列",16,DIM,'e')
        label(24,73,d['task'],20,FG,bold=True)
        label(1092,73,f"正式学習   {n:,} / 102,400 試合     {n/102400:.2%}",20,COLORS[0],'e',True)
        bar(24,99,1068,n,102400,COLORS[0])
        eta=(102400-n)/max(.01,d['speed'])
        finish=datetime.fromtimestamp(time.time()+eta,JST).strftime('%m月%d日 %H:%M:%S')
        if d['status'] not in ('running','evaluating','resuming') or not n:finish='—'
        elapsed=d['elapsed']
        mode='学習'
        if v.get('status')=='rendering' and d['status'] in ('complete','waiting'):
            mode='動画'
            elapsed=max(.1,time.time()-v['start'])
            eta=elapsed*(v['total']-v['done'])/max(1,v['done'])
            if v['done']:
                finish=datetime.fromtimestamp(time.time()+eta,JST).strftime('%m月%d日 %H:%M:%S')
        remaining=duration(eta) if finish!='—' or n==102400 else '—'
        label(24,126,f"{mode}経過 {duration(elapsed)}       残り {remaining}       完了予定 {finish} JST       {d['speed']:.1f} 試合/秒",16,DIM)
        label(1092,126,datetime.now(JST).strftime('%H:%M:%S 更新'),14,DIM,'e')
        for i,r in enumerate(['F1','F2']):
            meter(24+550*i,168,r+('   120 ms' if not i else '   完全復帰'),
                  sum(s['done'] for k,s in p.items() if k[0]==r),51200,COLORS[i])
        meter(24,203,'現在の世代',d['current'],128,COLORS[2],d['estimate'])
        meter(574,203,'モデル評価',d['eval'],292,COLORS[2])
        meter(24,238,'動画生成',v.get('done',0),v.get('total',0),COLORS[3])
        label(574,238,v.get('task','動画生成待ち')+'  '+names.get(v.get('status'),''),14,DIM)
        label(24,280,f"最高  {max(s['peak'] for s in p.values()):,}       平均  {d['avg']:,.0f}       1,000万点以上  {sum(s['wins'] for s in p.values()):,} 試合",19,FG,bold=True)
        for x,title in [(24,'方式'),(287,'進捗'),(514,'試合数'),(599,'世代'),(757,'最高点'),(912,'平均点'),(1089,'1,000万点以上')]:
            label(x,314,title,14,DIM,'w' if x==24 else 'e')
        for i,((r,m),s) in enumerate(sorted(p.items())):
            y=343+i*30
            col=COLORS[list(LABEL).index(m)]
            label(24,y,r+'    '+LABEL[m],15,col,bold=True)
            bar(145,y,145,s['done'],12800,col)
            for x,value in [(365,f"{s['done']/12800:.2%}"),(514,f"{s['done']:,} / 12,800"),(599,f"{s['g']} / 100"),
                            (757,f"{s['peak']:,}"),(912,f"{s['avg']:,.0f}"),(1089,str(s['wins']))]:
                label(x,y,value,15,FG,'e')
        top=max(10,((max(s['peak'] for s in p.values())+4999999)//5000000)*5)
        for i,r in enumerate(['F1','F2']):
            x=24+550*i
            label(x,597,r+'    方式別の累計最高点',15,DIM)
            for j in range(3):
                y=753-j*64
                label(x+45,y,f'{top*j/2:g}M',13,DIM,'e')
                canvas.create_line(x+53,y,x+515,y,fill='#273451')
            for j in range(5):label(x+53+j*115.5,771,str(j*25),12,DIM,'center')
            for j,m in enumerate(LABEL):
                pts=[x+53,753]
                for k,score in enumerate(p[r,m]['series'],1):
                    pts.extend([x+53+4.62*k,pts[-1],x+53+4.62*k,753-128*score/(top*1e6)])
                if len(pts)>2:canvas.create_line(*pts,fill=COLORS[j],width=2)
        label(24,797,'得点は完了世代を集計   /   横軸は世代   /   この画面を閉じても学習は継続します',13,DIM)
        canvas.scale('all',0,0,scale,scale)
    def refresh():
        try:draw(snapshot())
        except (OSError,ValueError,KeyError):pass
        root.after(1000,refresh)
    refresh()
    root.mainloop()


def monitor():
    import sys
    from phase2.progress import ROOT, locked, get
    from phase21.render import STATE
    from phase22 import progress
    from phase24 import status as trials
    auto=not set(sys.argv).intersection(('--phase1','--phase2','--phase21','--phase22','--seeds','--phase23','--phase24','--phase25'))
    import phase25
    recent=get(phase25.STATE)
    other=max(get(p).get('updated',0) for p in [trials.STATE,progress.SEEDS23,progress.SEEDS,progress.STATE])
    if '--phase25' in sys.argv or (auto and not locked() and recent.get('updated',0)>max(other,get(STATE).get('now',0))):
        phase25.show(BG,FG,DIM,COLORS,duration)
    elif '--phase24' in sys.argv or (auto and not locked() and trials.STATE.exists()
         and get(trials.STATE).get('updated',0)>max(get(progress.SEEDS23).get('updated',0),get(progress.SEEDS).get('updated',0),get(progress.STATE).get('updated',0),get(STATE).get('now',0))):
        trials.show(BG,FG,DIM,COLORS,duration)
    elif '--phase23' in sys.argv or (auto and not locked() and progress.SEEDS23.exists()
         and get(progress.SEEDS23).get('updated',0)>max(get(progress.SEEDS).get('updated',0),get(progress.STATE).get('updated',0),get(STATE).get('now',0))):
        progress.show(BG,FG,DIM,COLORS,duration,seeds=True,phase23=True)
    elif '--seeds' in sys.argv or (auto and not locked() and progress.SEEDS.exists()
         and get(progress.SEEDS).get('updated',0)>max(get(progress.STATE).get('updated',0),get(STATE).get('now',0))):
        progress.show(BG,FG,DIM,COLORS,duration,seeds=True)
    elif '--phase22' in sys.argv or (auto and not locked() and progress.STATE.exists()
                                  and get(progress.STATE).get('updated',0)>get(STATE).get('now',0)):
        progress.show(BG,FG,DIM,COLORS,duration)
    elif '--phase21' in sys.argv or (auto and STATE.exists() and not locked()):
        from phase21.dashboard import show
        show(BG,FG,DIM,COLORS,duration)
    elif '--phase1' not in sys.argv and (ROOT.exists() or '--phase2' in sys.argv or '--auto' in sys.argv):
        phase2_monitor()
    else:
        phase1_monitor()


if __name__=='__main__':
    monitor()
