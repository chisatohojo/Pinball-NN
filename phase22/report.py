"""Local comparison gallery, static and runtime asset inventories."""
import csv
import shutil
from runner import read,save
from phase22.release import MEDIA,REPORT,OUT,HERE,ff,JOBS,N


def table(file):
    with file.open(encoding='utf8') as f:return list(csv.DictReader(f))


def report():
    runtime=table(OUT/'restore/positions.csv')
    index={int(row['id']):row for row in runtime}
    rows=table(OUT/'atlas.csv')
    for row in rows:
        obj=index.get(int(row['id']),{})
        for k in ('frames','wrong_position','wrong_size','wrong_depth'):
            row[k]=obj.get(k,'')
    with (REPORT/'objects.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    mounts=read(OUT/'mounts.json')
    totals={k:sum(int(r[k]) for r in runtime) for k in ('frames','wrong_position','wrong_depth','wrong_size')}
    with (OUT/'restore/balls.csv').open() as f:
        overlap=sum(line.rstrip().endswith(',1') for line in f)
    verified=read(OUT/'verified.json')
    save(REPORT/'audit.json',dict(images=len(rows),observed=len(runtime),counts=totals,floor_overlap=overlap,
          frames=N,frames_sha256=verified.pop('frames.tsv'),variants=list(JOBS),
          masks=sum(int(r['mask_errors']) for r in rows),mounts=mounts,verified=verified))
    for i in [232399,11759,2426,233291]:
        args=[]
        for tag in ('before','restore','studio'):
            args.extend(['-i',MEDIA/f'{tag}-{i}.png'])
        ff(*args,'-filter_complex','[0:v]crop=365:416:0:0,scale=730:832:flags=bicubic,pad=730:940:0:0:black[a];'
           '[1:v]crop=730:940:0:0[b];[2:v]crop=730:940:0:0[c];[a][b][c]hstack=inputs=3,setsar=1',
           '-frames:v','1',MEDIA/f'compare-{i}.png')
    ff('-i',MEDIA/'compare-232399.png','-vf','scale=1644:706:flags=lanczos','-frames:v','1',REPORT/'comparison.png')
    shutil.copyfile(HERE/'preview.html',OUT/'index.html')
    print(totals)


if __name__=='__main__':report()
