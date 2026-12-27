"""Collect a compact Phase 1 report without publishing the raw trial directory."""
import csv
from statistics import mean, median
from evolution import METHODS
from runner import BASE, RUNS, read, verify, prepare
from results import BASELINE, HIGH

LABELS = ['CEM 8', 'CEM 16', 'CEM 32', 'GA 8']
COLORS = ['#55e0b4', '#ffb154', '#91bafe', '#ed8ecb']


def chart(series, output):
    limit = max(int(r['best']) for rows in series for r in rows)
    ceiling = max(12, ((limit+3999999)//4000000)*4)
    n = len(series[0])
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 610" width="1200" height="610">',
           '<rect width="1200" height="610" fill="#101827"/>',
           '<g font-family="Segoe UI, Yu Gothic UI, sans-serif" fill="#f4f7ff" font-size="18">']
    def text(x,y,value,color='#b3c1db',size=18,align='start'):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{align}" fill="{color}">{value}</text>')
    def ypos(v):
        return round(510-390*v/(ceiling*1e6),1)
    text(50,50,'Pinball-NN    /    1プレイの最高得点', '#ffffff', 28)
    text(50,84,'各方式の累計最高点   ・   ゲームオーバーまで（上限60分）')
    for i in range(5):
        y = ypos(i*ceiling*250000)
        svg.append(f'<path d="M100 {y}h1050" stroke="#33405c"/>')
        text(86,y+6,f'{i*ceiling//4}M',align='end')
    for i in range(11):
        text(100+105*i,542,round(n*i/10),align='middle')
    text(625,584,'世代',align='middle')
    y = ypos(10000000)
    svg.append(f'<path d="M100 {y}h1050" stroke="#f3f6ff" stroke-dasharray="4 6"/>')
    text(1145,y-10,'目標  1,000万点',align='end')
    for idx,rows in enumerate(series):
        color = COLORS[idx]
        text(642+idx*135,50,LABELS[idx],color,21)
        text(642+idx*135,84,f"{int(rows[-1]['best']):,}",color)
        line = 'M100 510'
        for g,r in enumerate(rows,1):
            x = 100+1050*g/n
            y = ypos(int(r['best']))
            line += f' H{x:.1f} V{y}'
        svg.append(f'<path d="{line}" stroke="{color}" fill="none" stroke-width="3"/>')
        svg.append(f'<circle cx="1150" cy="{y}" r="4" fill="{color}"/>')
    output.write_text('\n'.join(svg+['</g></svg>']),encoding='utf-8')


def collect(dest):
    prepare()
    dest.mkdir(parents=True,exist_ok=True)
    baseline = read(BASELINE/'summary.json')
    common = read(RUNS/'comparison/summary.json')
    series = []
    methods = []
    for key in METHODS:
        folder = RUNS/key
        state = read(folder/'state.json')
        end = state['generation']
        n = state['size']
        with (folder/'generations.csv').open() as f:
            generations = list(csv.DictReader(f))
        with (folder/'games.csv').open() as f:
            games = list(csv.DictReader(f))
        assert len(generations)==end and len(games)==2*end*n
        assert len({(r['generation'],r['member'],r['seed']) for r in games})==len(games)
        scores = [int(r['score']) for r in games]
        best = read(folder/'best.json')
        assert max(scores)==best['replay']['score']==state['maximum']
        verify(best)
        series.append(generations)
        selected = common[f'{key}-{end:04}']
        methods.append([key, len(games), max(scores), best['generation'], best['replay']['seed'],
                        round(best['replay']['ticks']/120,2), int(best['replay']['ended']),
                        sum(v>=10000000 for v in scores), round(mean(scores)), round(median(scores)),
                        sum(int(r['ended'])==0 for r in games), round(len(scores)/state['elapsed'],2),
                        selected['mean'],selected['maximum']])
    assert len({len(s) for s in series})==1
    chart(series, dest/'progress.svg')
    with (dest/'generations.csv').open('w',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['method',*series[0][0]])
        for key,rows in zip(METHODS,series):
            writer.writerows([[key,*r.values()] for r in rows])
    with (dest/'summary.csv').open('w',newline='') as f:
        writer = csv.writer(f)
        writer.writerow('method games peak generation seed seconds ended over10m mean median capped games_per_sec common_mean common_max'.split())
        for row in methods:
            writer.writerow(row)
            print(*row)
    with (dest/'comparison.csv').open('w',newline='') as f:
        writer = csv.writer(f)
        writer.writerow('model source_generation mean median peak mean_seconds capped'.split())
        for label,entry in common.items():
            writer.writerow([label,entry['source_generation'],entry['mean'],entry['median'],
                             entry['maximum'],entry['mean_seconds'],entry['capped']])
    for key in ('idle','random','common10'):
        if key in baseline:
            print(key,baseline[key]['mean'],baseline[key]['maximum'])
    verify(read(HIGH))
    (dest/'best.json').write_bytes(HIGH.read_bytes())


if __name__=='__main__':
    collect(BASE/'highlights')
