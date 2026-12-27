"""Independent read-only GUI for the visual inspection and replay jobs."""
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from runner import BASE,save
from phase2.progress import JST,get,alive

OUT=BASE/'out22'
STATE=OUT/'progress.json'
TITLE='Pinball-NN  /  Phase 2.2　描画調査'
SEEDS=OUT/'seeds/progress.json'
SEED_TITLE='Pinball-NN  /  F2　1億点チャレンジ'
SEEDS23=BASE/'out23/seeds/progress.json'
TITLE23='Pinball-NN  /  Phase 2.3　1億点チャレンジ'


def update(stage,title,start,step,total=6,frames=0,limit=0):
    save(STATE,dict(pid=os.getpid(),stage=stage,title=title,start=start,step=step,total=total,
                    frames=frames,limit=limit,updated=time.time()))


def launch(seeds=False,phase23=False):
    import ctypes
    if ctypes.windll.user32.FindWindowW(None,TITLE23 if phase23 else SEED_TITLE if seeds else TITLE):return
    exe=Path(sys.executable).with_name('pythonw.exe')
    subprocess.Popen([exe if exe.exists() else sys.executable,BASE/'monitor.py','--phase23' if phase23 else '--seeds' if seeds else '--phase22'],
                     cwd=BASE,creationflags=subprocess.CREATE_NO_WINDOW)


def show(bg,fg,dim,colors,clock,seeds=False,phase23=False):
    import tkinter as tk
    root=tk.Tk()
    root.title(TITLE23 if phase23 else SEED_TITLE if seeds else TITLE)
    screen=tk.Canvas(root,width=780,height=370,bg=bg,highlightthickness=0)
    screen.pack()
    def label(x,y,text,size=16,color=fg,anchor='w'):
        screen.create_text(x,y,text=text,fill=color,font=('Yu Gothic UI',-size),anchor=anchor)
    def bar(y,done,n,color):
        screen.create_rectangle(28,y,750,y+10,width=0,fill='#29334d')
        screen.create_rectangle(28,y,28+722*min(1,done/max(n,1)),y+10,width=0,fill=color)
    def refresh():
        d=get(SEEDS23 if phase23 else SEEDS if seeds else STATE)
        screen.delete('all')
        stage=d.get('stage','wait')
        if stage=='running' and not alive(d['pid']):stage='error'
        elapsed=(time.time() if stage=='running' else d.get('updated',0))-d.get('start',0)
        label(28,32,'F2　1億点チャレンジ' if seeds else 'Phase 2.2　描画調査と比較映像',24)
        label(750,32,dict(wait='待機',error='異常停止',running='処理中',complete='完了',paused='中断')[stage],19,colors[1 if stage=='error' else 0],'e')
        if seeds:
            best=d.get('best',{})
            score=max(0,best.get('score',0))
            done,total=d.get('done',0),d.get('total',1)
            label(28,84,f"最高 {score:,} 点　 seed {best.get('seed','—')}",21)
            label(750,84,f"1億点までの進捗　{score/100000000:.2%}",17,fg,'e')
            bar(109,score,100000000,colors[0])
            label(28,152,f"別シード試行　{d.get('workers',0)}並列　追加学習なし")
            label(750,152,f"{done:,} / {total:,} 試合　{done/total:.2%}",17,fg,'e')
            bar(177,done,total,colors[2])
            label(28,218,'最高記録の生存時間　'+clock(best.get('ticks',0)/120))
            label(750,218,f"1億点到達　{d.get('hits',0)} 回",19,colors[0],'e')
            label(28,264,'処理経過　'+clock(elapsed)+'　　時間制限なし・ゲームオーバーまで',16,dim)
            label(28,306,'F2　完全復帰　/　CEM 32　/　第89世代　/　個体1',17)
            if phase23:label(750,306,'seed 210000 ～ 309999',16,dim,'e')
            label(28,344,'この画面を閉じても試行は継続します。',14,dim)
            root.after(1000,refresh)
            return
        label(28,84,d.get('title','開始待ち'),18)
        step,total=d.get('step',0),d.get('total',6)
        label(750,84,f'{step} / {total} 工程　{step/total:.2%}',16,fg,'e')
        bar(109,step,total,colors[0])
        frames,n=d.get('frames',0),d.get('limit',0)
        label(28,152,'比較用リプレイの描画')
        label(750,152,f'{frames:,} / {n:,} フレーム　{frames/max(1,n):.2%}',16,fg,'e')
        bar(177,frames,n,colors[2])
        label(28,218,'経過時間　'+clock(elapsed),16,dim)
        label(750,218,datetime.now(JST).strftime('%H:%M:%S JST'),15,dim,'e')
        label(28,264,'F2　固定モデル　/　CEM 32　/　第89世代　/　seed 10178',18)
        label(28,306,'照合対象　65,708,500 点　　全233,300判断　　画像318枚　　深度302枚',16,colors[0])
        label(28,344,'この画面を閉じても処理は継続します。',14,dim)
        root.after(1000,refresh)
    refresh()
    root.mainloop()
