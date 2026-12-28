"""A portable, offline handoff with video-relative cues and checksums."""
import csv
import json
import shutil
import subprocess
from html import escape
from phase25 import BASE,ROOT,KIT,DOC,GRAPHS,STILLS,LICENSE,read,save,notify
from phase25.clips import NAMES,TITLE
from phase25.edit import TRIO,CROSS,FULL,FINAL,name
from phase23.render import sha
from phase24.movie import inspect

HERE=BASE/'phase25'
CHARTS={'01_distribution':'100万試合の得点分布','02_training_phase1':'Phase 1 の学習推移','03_training_F2':'F2 の学習推移'}


def stamp(frame):
    s,ms=divmod(round(frame*1000/60),1000)
    return f'{s//3600:02}:{s//60%60:02}:{s%60:02}.{ms:03}'


def rel(p):return p.relative_to(KIT).as_posix()


def rows():
    edits=read(ROOT/'edit.json')
    moments=edits['moments']
    items=[]
    def add(tag,title,group,n,frame,note):
        if not 0<=frame<n:raise ValueError(tag)
        items.append(dict(tag=tag,path=rel(name(tag)),title=title,group=group,frames=n,
                          duration=stamp(n).split('.')[0],frame=frame,time=stamp(frame),note=note))
    notes=['重みはすべて0。自動発射だけで進む比較基準です。','CEM32の第1世代。最初の60秒です。',
           '第50世代時点の最高個体。選出元は第27世代です。','第100世代時点の最高個体。選出元は第51世代です。',
           '04と同じプレイです。受理入力を右欄で確認できます。','左右別に120 ms、同じ側の再押下を禁止します。',
           '同じ側のフリッパーが初期角度に戻るまで再押下を禁止します。']
    for i in range(7):
        tag=NAMES[i]
        add(tag,TITLE[i],'学習段階' if i<4 else '操作制限',3600,moments[tag]['action'],notes[i]+'　seed 50001')
    add(TRIO,'F0・F1・F2 同時比較','操作制限',3600,moments[NAMES[5]]['action'],'左からF0、F1、F2。同じ重み・同じseedの3試合。音声は3面の効果音を合成しました。')
    for i,description in enumerate(['ミッション達成で10,598,000点。最終10,648,000点。','60分制限を解除したseed 10178。','Phase 2.3の10万試合中の最高。seed 257213。'],7):
        t=NAMES[i]
        add(t,TITLE[i],'記録',3840,moments[t]['first'] if i==7 else moments[t]['frame'],description+' 最後の60秒と終了後4秒。')
    add(CROSS,'1億点 初突破','記録',1201,600,'第3球のクラッシュボーナスで99,455,000点から100,527,750点へ。')
    add(FULL,'103,074,000点 全編','記録',331407,319367,'初突破と最高記録は同一試合。seed 928940。最終スコアは最後の1フレームで確定します。')
    add(FINAL,'最高記録のゲームオーバー','記録',1440,moments[FINAL]['frame'],'最後の20秒に終了後4秒を加えた別カットです。')
    for (tag,src,frame,before,after),title in zip(edits['cuts'],['1,000万点の瞬間','一度に500万点加算','終盤のミッション達成','1億点までの15秒','最後の落下と最高得点']):
        event=moments[FINAL]['frame'] if src==FINAL else frame
        add(tag,title,'短尺',60*(before+after),60*before+event-frame,f'抜粋元 {src}　{stamp(event)} 前後。横長・等速。')
    return items


def table(path,lines):
    with path.open('w',newline='',encoding='utf-8-sig') as f:csv.writer(f).writerows(lines)


def publish(items):
    charts=[]
    catalog=[['種類','ファイル','タイトル','画面サイズ','フレーム数','長さ','内容']]
    markers=[['ファイル','見どころ','ファイル内時刻','フレーム（0始まり）','内容']]
    for r in items:
        catalog.append([r['group'],r['path'],r['title'],'1920x1080',r['frames'],stamp(r['frames']),r['note']])
        markers.append([r['path'],r['title'],r['time'],r['frame'],r['note']])
    for i,title in [(243674,'500万点加算'),(315743,'終盤のミッション'),(331406,'最終得点')]:
        markers.append([rel(name(FULL)),title,stamp(i),i,'全編タイムライン'])
    for key,title in CHARTS.items():
        a,b=[rel(GRAPHS/(key+suffix+'.png')) for suffix in ('','_4K')]
        charts.append(f'<article><a href="{a}"><img src="{a}" alt="{title}"></a>{title}　<a href="{b}">4K ↗</a></article>')
        for size,p in zip(['1920x1080','3840x2160'],[a,b]):catalog.append(['グラフ',p,title,size,'','',''])
    titles={v['tag']:v['title'] for v in items}
    stills=[]
    for src,index,tag in read(ROOT/'edit.json')['images']:
        p=rel(STILLS/(tag+'.png'))
        title={'12_before':'1億点直前','12_after':'1億点突破直後','13_bonus':'500万点加算','13_highscore':'最終得点'}.get(tag,titles[src])
        if tag.endswith('_score'):title+='・得点'
        stills.append(f'<a href="{p}"><img loading="lazy" src="{p}" alt="{escape(title)}">{escape(title)}<small>{src}　{stamp(index)}</small></a>')
        catalog.append(['静止画',p,title,'1920x1080','','',f'{src}　{stamp(index)}'])
    table(DOC/'catalog.csv',catalog)
    table(DOC/'markers.csv',markers)
    template=(HERE/'template.html').read_text(encoding='utf8')
    page=template.replace('/* data */[]',json.dumps(items,ensure_ascii=False)).replace('<!-- charts -->',''.join(charts)).replace('<!-- stills -->',''.join(stills))
    (KIT/'index.html').write_text(page,encoding='utf8')


def package():
    for folder in [GRAPHS,DOC,LICENSE]:folder.mkdir(parents=True,exist_ok=True)
    notify(3,'得点分布と学習推移を描画中',0,22)
    subprocess.run(['node',HERE/'charts.js',GRAPHS],cwd=BASE,check=True)
    for src,dst in [('phase24/results/distribution.csv','distribution'),('highlights/generations.csv','phase1'),('phase2/results/generations.csv','phase2')]:
        shutil.copyfile(BASE/src,GRAPHS/(dst+'.csv'))
    for src,dst in [('data/NOTICE.md','NOTICE.md'),('data/CC0-LICENSE.txt','CC0-LICENSE.txt'),('build/engine/LICENSE','SpaceCadetPinball-MIT.txt')]:
        shutil.copyfile(BASE/src,LICENSE/dst)
    for filename in ['guide','credits','quality']:
        shutil.copyfile(HERE/(filename+'.txt'),(LICENSE if filename=='credits' else DOC)/(filename+'.txt'))
    for file in ('qc.json','motion.json'):shutil.copyfile(ROOT/file,DOC/file)
    items=rows()
    publish(items)
    for i,r in enumerate(items,1):
        notify(3,'映像・音声の検査　'+r['title'],i,22)
        inspect(KIT/r['path'],r['frames'])
    notify(3,'引き渡し用ハッシュ一覧の作成',20,22)
    manifest=KIT/'SHA256SUMS.txt'
    manifest.write_text(''.join(sha(p)+'  '+rel(p)+'\n' for p in sorted(KIT.rglob('*')) if p.is_file() and p!=manifest),encoding='utf8')
    save(ROOT/'items.json',items)
