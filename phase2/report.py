"""Publish compact results, keeping every individual trial in out2."""
import csv
import gzip
import hashlib
import json
import zlib
from pathlib import Path
from runner import BASE, read, save
from phase2.native import OUT, build, verify
from phase2.experiment import ROOT, RULES, METHODS, stats

RESULT=BASE/'phase2'/'results'


def csvfile(name,data):
    with (RESULT/name).open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)


def trial_inputs(rule,method,g,member,seed):
    from phase2.native import split
    d=ROOT/rule/method/'trials'/f'{g:04}'
    traces=zlib.decompress((d/'inputs.z').read_bytes()).splitlines()
    with (d/'games.csv').open() as f:
        for i,row in enumerate(csv.DictReader(f)):
            if int(row['member'])==member and int(row['seed'])==seed:
                return split(traces[i])
    raise ValueError('Unknown trial')


def bests():
    for r in ('F1','F2'):
        for name in ['first-10m','record']:
            p=ROOT/r/(name+'.json')
            model=read(p)
            row=verify(model)
            ins=trial_inputs(r,model['method'],model['generation'],model['member'],row['seed'])
            assert all(ins[k]==model[k] for k in ins)
            print(r,name,model['method'],model['generation'],model['member'],row)
            (RESULT/f'{r}-{name}.json.gz').write_bytes(gzip.compress(p.read_bytes(),mtime=0))


def collect():
    if not (ROOT/'completed.json').exists():
        raise RuntimeError('Wait for completion')
    build()
    RESULT.mkdir(exist_ok=True)
    bests()
    summaries=[]
    grouped={}
    stages=[]
    curves=[]
    common=[]
    for rule in RULES:
        totals=[]
        for method in METHODS:
            path=ROOT/rule/method
            for stage in (['before'] if rule=='F0' else ['before','after50','after100']):
                data=read(path/stage/'summary.json')
                rows=data['rows']
                assert [r['seed'] for r in rows[:10]]==list(range(50001,50011))
                stages.append(dict(rule=rule,method=method,stage=stage,**stats(rows[:10])))
                for i,r in enumerate(rows):
                    common.append(dict(rule=rule,method=method,stage=stage,kind='common' if i<10 else 'record',**r))
            if rule=='F0':continue
            games=[]
            for g in range(1,101):
                folder=path/'trials'/f'{g:04}'
                with (folder/'games.csv').open() as f:
                    rows=[{k:int(v) for k,v in row.items()} for row in csv.DictReader(f)]
                expected=[(m,10000+2*g+j) for m in range(64) for j in range(2)]
                assert [(row['member'],row['seed']) for row in rows]==expected
                traces=zlib.decompress((folder/'inputs.z').read_bytes()).splitlines()
                assert [len(b) for b in traces]==[(row['ticks']+1)//2 for row in rows]
                metrics=read(folder/'metrics.json')
                assert metrics['peak']==max(r['score'] for r in rows)
                curves.append(dict(rule=rule,method=method,**metrics))
                games.extend(generation_row(g,m) for m in rows)
            totals.extend(games)
            s=aggregate(games)
            assert s['peak']==read(path/'best.json')['replay']['score']
            summaries.append(dict(rule=rule,method=method,**s))
        if totals:grouped[rule]=aggregate(totals)
    assert len(common)==292
    csvfile('training.csv',summaries)
    csvfile('evaluation.csv',stages)
    csvfile('seeds.csv',common)
    csvfile('generations.csv',curves)
    save(RESULT/'totals.json',grouped)
    for item in summaries:print(item)
    for rule in RULES:
        sample=[x for x in common if x['rule']==rule and x['stage']=='before' and x['kind']=='common']
        print('Before',rule,stats(sample))
    print('After',grouped)
    protected=OUT/'protected.json'
    if protected.exists():
        files=read(protected)
        assert all(hashlib.sha256((BASE/p).read_bytes()).hexdigest()==h for p,h in files.items())
        print(len(files),'unchanged')


def generation_row(g,row):
    return dict(generation=g,**row)


def aggregate(rows):
    best=max(rows,key=lambda r:r['score'])
    ended=[r for r in rows if r['ended']]
    top=max(ended,key=lambda r:r['score'])
    return dict(**stats(rows),generation=best['generation'],member=best['member'],seed=best['seed'],
                best_seconds=round(best['ticks']/120,3),ended=best['ended'],
                ended_peak=top['score'],ended_wins=sum(r['score']>=10000000 for r in ended))


if __name__=='__main__':
    collect()
