"""Phase 2.5. Existing episodes only."""
import os
import time
import sys
from runner import BASE,read,save
from phase2.progress import get,alive,JST

ROOT=BASE/'out25'
KIT=ROOT/'Pinball-NN_Editor'
MEDIA=KIT/'01_video'
STILLS=KIT/'02_stills'
GRAPHS=KIT/'03_graphs'
SHORTS=KIT/'04_shorts'
DOC=KIT/'05_info'
LICENSE=KIT/'06_license'
GAME=BASE/'out24/media/full-928940.mp4'
LOG=BASE/'out24/render/928940/part0'
STATE=ROOT/'progress.json'
STAGES=['完成映像の検査','既存リプレイの書き出し','比較映像・見どころ・静止画','グラフ・資料・納品検査']
TITLE='Pinball-NN　Phase 2.5　編集素材'

def notify(i,task,n,total,status='running'):
    old=get(STATE)
    now=time.time()
    save(STATE,dict(stage=i,task=task,n=n,total=total,status=status,pid=os.getpid(),updated=now,
                    start=old.get('start',now) if old.get('stage')==i else now))

def show(bg,fg,dim,colors,duration):
    import tkinter as tk
    from datetime import datetime
    root=tk.Tk()
    root.title(TITLE)
    screen=tk.Canvas(root,width=790,height=395,bg=bg,highlightthickness=0)
    screen.pack()
    def label(x,y,s,size=16,c=fg):
        screen.create_text(x,y,anchor='w',text=s,font=('Yu Gothic UI',-size,'bold'),fill=c)
    def refresh():
        d=get(STATE)
        screen.delete('all')
        i=d.get('stage',0)
        r=d.get('n',0)/max(d.get('total',1),1)
        t=d.get('status','wait')
        if t=='running' and not alive(d['pid']):t='wait' if r==1 else 'error'
        label(25,32,TITLE,24)
        label(648,32,dict(complete='完了',running='実行中',wait='待機中',error='異常停止')[t],19,colors[1 if t=='error' else 0])
        for j,s in enumerate(STAGES):
            y=83+j*51
            p=1 if j<i else r if j==i else 0
            label(25,y,f'0{j+1}　{s}',17,fg if j<=i else dim)
            label(650,y,f'{p:.2%}',16,colors[0])
            screen.create_rectangle(25,y+17,755,y+24,width=0,fill='#29334d')
            screen.create_rectangle(25,y+17,25+730*p,y+24,width=0,fill=colors[2])
        label(25,300,d.get('task','準備中'))
        elapsed=(time.time() if t=='running' else d.get('updated',0))-d.get('start',0)
        eta=elapsed*(1-r)/r if t=='running' and r>.001 else None
        target=datetime.fromtimestamp(time.time()+eta,JST).strftime('%H:%M:%S') if eta else '—'
        label(25,341,'工程経過 '+duration(elapsed)+'　 推定残り '+(duration(eta) if eta else '—')+'　 工程終了予定 '+target+' JST',15,dim)
        label(25,373,'画面を閉じても処理は続きます。',14,dim)
        root.after(1000,refresh)
    refresh()
    root.mainloop()
