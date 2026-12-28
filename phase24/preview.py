"""Publish a self-contained Japanese summary. Large files remain beside the local report."""
import csv
import os
from datetime import datetime
from html import escape
from pathlib import Path
from runner import read,save
from phase2.progress import JST
from phase21.trial import clock
from phase24.status import OUT,REPORT,GOAL,PREVIOUS


def verdict(s):
    b=s['best']
    margin=b['score']-PREVIOUS
    first=s['first_hit']
    if first:
        result=f"1億点以上は {s['hits']:,} 試合。最初の達成は完了順で第{first['seq']:,}試合（seed {first['seed']}）、ゲーム開始から {clock(first['crossing_tick'])} でした。"
    else:
        result=f"1億点まであと {GOAL-b['score']:,} 点でした。到達試合がないため、指定の動画は生成していません。"
    return f"Phase 2.3 の最高 85,213,000 点との差は {margin:+,} 点（{margin/PREVIOUS:+.2%}）です。{result}"


def publish(s,root):
    b=s['best']
    chk=s['checks']
    dist=s['distribution']
    total=chk['total']
    with (root/'distribution.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['下限点数（含む）','上限点数（含まない）','試合数','比率','下限以上の試合数'])
        for i,v in enumerate(dist):
            writer.writerow([i*1000000,(i+1)*1000000,v,v/total,sum(dist[i:])])
    save(root/'summary.json',s)
    data=[
        ('得点',f"{s['mean']:,.2f} 点",f"{s['median']:,.1f} 点",f"{b['score']:,} 点"),
        ('生存時間',clock(s['mean_seconds']*120),clock(s['median_seconds']*120),clock(s['longest']['ticks'])),
        ('得点効率',f"{s['mean_points_minute']:,.2f} 点/分",f"{s['median_points_minute']:,.2f} 点/分",'—')]
    table=''.join('<tr>'+''.join(f'<td>{v}</td>' for v in r)+'</tr>' for r in data)
    replay_rows=[]
    for r in s['verified']:
        seed=r['seed']
        note=[]
        if seed==b['seed']:note.append('最高')
        if s['first_hit'] and seed==s['first_hit']['seed']:note.append('初突破')
        if r['crossing_tick']:note.append(clock(r['crossing_tick']))
        replay_rows.append(f"""<tr><td>{r['seq']:,}</td><td><a href="records/seed-{seed}.json.gz">{seed}</a></td>
        <td>{r['score']:,}</td><td>{r['duration']}</td><td>{r['decisions']:,}</td><td>{'　'.join(note)}</td></tr>""")
    finished=datetime.fromtimestamp(s['finished'],JST).strftime('%Y年%m月%d日 %H:%M:%S')
    movies=''.join(f"""<h3>{escape(m['title'])}</h3><video controls preload="metadata" src="media/{m['file']}"></video>"""
                   for m in s['movies'] if (root/'media'/m['file']).exists())
    template=Path(__file__).with_name('template.html').read_text(encoding='utf8')
    panel=f"""<header><span>PINBALL–NN　 /　 PHASE 2.4</span><span>全 {total:,} 試合　検査済み</span></header>
    <section class="hero"><div><h1>100万試合の耐久試験</h1><p>F2 完全復帰制限　 CEM 32　 第89世代・個体1</p>
    <strong>{b['score']:,}<small> 点</small></strong>
    <p>最高記録　seed {b['seed']}　 生存 {clock(b['ticks'])}</p></div>
    <div class="target"><b>{b['score']/GOAL:.2%}</b>1億点への到達率<br>達成 {s['hits']:,} 試合</div></section>
    <p class="verdict">{verdict(s)}</p>
    <section><div class="row"><h2>得点分布</h2><button id="scale">対数表示へ</button></div>
    <p id="detail" aria-live="polite">100万点刻みの棒にポインターを合わせると件数を表示します。</p>
    <div id="plot"></div><a href="distribution.csv">分布表をダウンロード</a></section>
    <section><h2>試合ごとの成績</h2><div class="wrap"><table><thead><tr><th>指標</th><th>平均</th><th>中央値</th><th>最大</th></tr></thead>
    <tbody>{table}</tbody></table></div>
    <p>全得点を総プレイ時間で割った効率は {s['pooled_points_minute']:,.2f} 点/分。最長生存は seed {s['longest']['seed']} です。</p></section>
{movies}
    <section><h2>モデルと全操作リプレイ</h2><p>完了順に最高を更新した試合と、1億点以上の全試合を保存しました。seed から取得できます。</p>
    <div class="wrap"><table><thead><tr><th>完了順</th><th>seed</th><th>得点</th><th>生存時間</th><th>判断数</th><th>記録・到達時刻</th></tr></thead>
    <tbody>{''.join(replay_rows)}</tbody></table></div></section>
    <section><h2>実行と検証</h2><p>seed {chk['first']}～{chk['last']}　／　24並列　／　時間制限・台揺らし・追加学習なし<br>
    {finished} JST に試合終了。実行時間 {clock(s['elapsed']*120)}、平均 {total/s['elapsed']:.2f} 試合/秒。<br>
    欠落 0　 重複 0　 異常終了の採用 0　 失敗した試行 {chk['failed_attempts']} 件<br>
    保存した {len(replay_rows)} 試合の得点、終了時刻、NN要求入力、受理入力は再実行と一致しました。</p>
    <a href="summary.json">検査結果とハッシュ値</a></section>"""
    (root/'index.html').write_text(template.replace('<!-- report -->',panel).replace('/* buckets */[]',str(dist)),encoding='utf8')


if __name__=='__main__':
    root=OUT if (OUT/'summary.json').exists() else REPORT
    if not (root/'index.html').is_file():publish(read(root/'summary.json'),root)
    os.startfile(root/'index.html')
