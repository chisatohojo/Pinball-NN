"""Dashboard state is independent of the simulation process and its database."""
import ctypes
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from runner import BASE
from phase2.progress import JST,alive,get

FIRST=310000
COUNT=1000000
END=FIRST+COUNT
WORKERS=24
OUT=BASE/'out24'
STATE=OUT/'progress.json'
PAUSE=OUT/'pause.flag'
REPORT=BASE/'phase24/results'
TITLE='Pinball-NN  /  Phase 2.4　100万試合'
GOAL=100000000
PREVIOUS=85213000


def launch():
    if ctypes.windll.user32.FindWindowW(None,TITLE):return
    exe=Path(sys.executable).with_name('pythonw.exe')
    subprocess.Popen([exe if exe.exists() else sys.executable,BASE/'monitor.py','--phase24'],
                     cwd=BASE,creationflags=subprocess.CREATE_NO_WINDOW)


def request_pause():
    OUT.mkdir(parents=True,exist_ok=True)
    PAUSE.touch()


def metrics(d,now):
    stage=d.get('stage','wait')
    if stage in ('running','pausing','starting','processing') and not alive(d['pid']):stage='error'
    n=d.get('done',0)
    elapsed=d.get('elapsed',0)
    if stage in ('running','pausing'):elapsed+=max(0,now-d['updated'])
    rate=n/max(1,elapsed)
    eta=(COUNT-n)/rate if stage=='running' and n>=WORKERS and rate else None
    return stage,n,elapsed,rate,eta


def show(bg,fg,dim,colors,clock):
    import tkinter as tk
    root=tk.Tk()
    root.title(TITLE)
    root.configure(bg=bg)
    root.resizable(False,False)
    screen=tk.Canvas(root,width=970,height=666,bg=bg,highlightthickness=0)
    screen.pack()
    def text(x,y,s,size=16,color=fg,anchor='w',bold=False):
        screen.create_text(x,y,text=s,fill=color,anchor=anchor,font=('Yu Gothic UI',-size,'bold' if bold else 'normal'))
    def bar(x,y,width,f,color,h=8):
        screen.create_rectangle(x,y,x+width,y+h,fill='#29334d',width=0)
        screen.create_rectangle(x,y,x+width*min(1,max(0,f)),y+h,fill=color,width=0)
    def control():
        stage=metrics(get(STATE),time.time())[0]
        if stage in ('running','starting'):request_pause()
        elif stage in ('paused','error','wait'):
            subprocess.Popen([sys.executable,'-m','phase24.run'],cwd=BASE,creationflags=subprocess.CREATE_NO_WINDOW)
        elif stage=='complete':os.startfile(OUT/'index.html')
    button=tk.Button(root,command=control,font=('Yu Gothic UI',-16,'bold'),relief='flat',cursor='hand2',
                     bg='#273953',fg=fg,activebackground='#345070',activeforeground='white')
    button.place(x=786,y=608,width=154,height=37)
    stages=dict(wait='待機',starting='準備中',running='実行中',pausing='中断処理中',paused='中断',
                processing='検証・出力中',complete='完了',error='異常停止')
    def refresh():
        d=get(STATE)
        now=time.time()
        stage,n,elapsed,speed,eta=metrics(d,now)
        best=d.get('best') or {}
        score=best.get('score',0)
        screen.delete('all')
        text(28,32,'Phase 2.4　1億点チャレンジ',24,fg,bold=True)
        text(485,32,'F2   /   CEM 32   /   第89世代・個体1',16,dim)
        text(940,32,stages[stage],19,colors[1 if stage in ('paused','error') else 0],'e',True)
        text(28,84,f'{score:,} 点',32,fg,bold=True)
        text(310,84,f"最高記録　seed {best.get('seed','—')}",16,dim)
        text(940,84,f"1億点への到達率　{score/GOAL:.2%}　　 達成 {d.get('hits',0):,} 回",18,colors[0],'e')
        bar(28,111,912,score/GOAL,colors[0])
        text(28,151,f'全体　{n:,} / {COUNT:,} 試合　{n/COUNT:.2%}',20,fg,bold=True)
        text(940,151,f"{d.get('active',0)} 並列中　　{speed:,.2f} 試合/秒",17,colors[2],'e')
        bar(28,174,912,n/COUNT,colors[2])
        text(28,209,'経過　'+clock(elapsed),16,dim)
        text(281,209,'推定残り　'+(clock(eta) if eta is not None else '—'),16,dim)
        finish=datetime.fromtimestamp(now+eta,JST).strftime('%m/%d %H:%M:%S') if eta is not None else '—'
        if n==COUNT:finish=datetime.fromtimestamp(d.get('finished') or d['updated'],JST).strftime('%m/%d %H:%M:%S')
        text(940,209,('試合終了　' if n==COUNT else '試合完了予定　')+finish+' JST',16,dim,'e')
        text(28,253,'担当別の進捗',17,fg,bold=True)
        text(940,253,'seed 310000 ～ 1309999　 /　 追加学習なし　 /　 時間制限なし',15,dim,'e')
        for i,value in enumerate(d.get('lanes',[0]*WORKERS)):
            x=28+i//8*312;y=286+i%8*36
            total=len(range(FIRST+i,END,WORKERS))
            text(x,y,f'{i+1:02}',14,colors[2],bold=True)
            text(x+37,y,f'{value:,} / {total:,}',14)
            text(x+285,y,f'{value/total:.2%}',14,fg,'e')
            bar(x,y+12,285,value/total,colors[0],4)
        text(28,580,d.get('task','準備中'),16,colors[1] if stage=='error' else fg)
        text(28,625,'画面を閉じても実行は続きます。中断時は進行中の試合を終えて保存します。',15,dim)
        caption={'complete':'結果を開く','starting':'中断','running':'中断','paused':'再開','wait':'開始','error':'再開'}.get(stage,'処理中')
        button.configure(text=caption,state='disabled' if caption=='処理中' else 'normal')
        root.after(1000,refresh)
    refresh()
    root.mainloop()
