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


def monitor():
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
