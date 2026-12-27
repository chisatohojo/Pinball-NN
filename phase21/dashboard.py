"""Read-only Phase 2.1 view. No ETA until the game has actually finished."""
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
import tkinter as tk
from runner import BASE
from phase2.progress import get,alive,JST
from phase21.render import FAST,STATE


def launch():
    python=Path(sys.executable).with_name('pythonw.exe')
    subprocess.Popen([python if python.exists() else sys.executable,BASE/'monitor.py','--phase21'],
                     cwd=BASE,creationflags=subprocess.CREATE_NO_WINDOW)


def info():
    data=get(STATE)
    stage=data.get('stage','wait')
    tick=score=0
    if stage!='wait':
        try:tick,score=map(int,(FAST/'current.txt').read_text().split())
        except (ValueError,OSError):pass
    if stage not in ('wait','complete','error','interrupted') and not alive(data['pid']):
        stage='error'
    now=time.time() if stage in ('sim','render','assemble','finish') else data.get('now',0)
    elapsed=max(0,now-data.get('start',now))
    done,total=data.get('done',0),data.get('total',0)
    eta=None
    if stage=='render' and 0<done<total:
        eta=elapsed*(total-done)/done
    if stage=='complete':eta=0
    stats=get(FAST/'runtime.json')
    speed=tick/120/max(.001,elapsed) if stage=='sim' else stats.get('speed',0)
    return dict(stage=stage,tick=tick,score=score,done=done,total=total,eta=eta,elapsed=elapsed,
                task=data.get('task','開始待ち'),speed=speed)


def show(bg,fg,dim,colors,clock):
    root=tk.Tk()
    root.title('Pinball-NN   /   Phase 2.1　耐久試験')
    root.configure(bg=bg)
    canvas=tk.Canvas(root,width=790,height=440,bg=bg,highlightthickness=0)
    canvas.pack()
    def label(x,y,s,size=16,c=fg,anchor='w',bold=False):
        canvas.create_text(x,y,anchor=anchor,text=s,fill=c,
                           font=('Yu Gothic UI',-size,'bold' if bold else 'normal'))
    def bar(y,frac,c):
        canvas.create_rectangle(30,y,760,y+9,fill='#273451',width=0)
        canvas.create_rectangle(30,y,30+730*min(1,frac),y+9,fill=c,width=0)
    def refresh():
        d=info()
        canvas.delete('all')
        stage=d['stage']
        label(30,33,'Phase 2.1　耐久試験',24,fg,bold=True)
        label(760,33,'F2 完全復帰   /   CEM 32   /   第89世代',16,dim,'e')
        task={'error':'異常停止','interrupted':'中断'}.get(stage,d['task'])
        label(30,76,task,19,colors[1 if stage in ('error','interrupted') else 0],bold=True)
        label(30,130,f"{d['score']:,} 点",36,fg,bold=True)
        label(760,130,'ゲーム内時間   '+clock(d['tick']/120),23,fg,'e')
        ratio=d['score']/100000000
        label(30,180,'1億点への到達率',17,colors[0])
        label(760,180,f'{ratio:.2%}',18,colors[0],'e')
        bar(200,ratio,colors[0])
        done,total=d['done'],d['total']
        label(30,247,'動画生成',17,colors[2])
        label(760,247,f'{done:,} / {total:,} フレーム　{done/max(1,total):.2%}' if total else '待機中',17,colors[2],'e')
        bar(268,done/max(1,total),colors[2])
        label(30,310,'シミュレーション速度   '+(f"{d['speed']:,.1f} 倍速" if d['speed'] else '計測中'))
        label(760,310,f"処理経過   {clock(d['elapsed'])}",16,fg,'e')
        eta=d['eta']
        finish='—'
        if eta is not None:
            finish=datetime.fromtimestamp((time.time()+eta if eta else get(STATE).get('now',time.time())),JST).strftime('%m/%d %H:%M:%S')
        label(30,355,'推定残り   '+(clock(eta) if eta is not None else '—'))
        label(760,355,('終了日時   ' if stage=='complete' else '描画完了予定   ')+finish+' JST',16,fg,'e')
        label(30,410,'試験中は終了時刻を予測しません。画面を閉じても処理は継続します。',14,dim)
        label(760,410,datetime.now(JST).strftime('%H:%M:%S 更新'),14,dim,'e')
        root.after(1000,refresh)
    refresh()
    root.mainloop()
