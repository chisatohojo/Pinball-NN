"""Prepare the local Japanese preview. Data is embedded for use from file://."""
import csv
import json
from pathlib import Path
from phase2.video import OUT, MEDIA, ff
from phase2.report import RESULT


def preview():
    def table(file):
        with (RESULT/file).open(encoding='utf8') as f:
            return list(csv.DictReader(f))
    data=dict(train=table('training.csv'),eval=table('evaluation.csv'),curves={})
    for r in table('generations.csv'):
        curve=data['curves'].setdefault(r['rule']+r['method'],dict(peak=[],avg=[]))
        curve['peak'].append(int(r['best']))
        curve['avg'].append(float(r['avg']))
    template=Path(__file__).with_name('template.html').read_text(encoding='utf8')
    for rule in ('F1','F2'):
        path=f'{rule}/record.json'
        if not (OUT/'experiment'/path).exists():
            template=template.replace('experiment/'+path,'archive/'+path)
    (OUT/'index.html').write_text(template.replace('__REPORT__',json.dumps(data)),encoding='utf8')
    for tag,dst in [('original','before'),('corrected','after')]:
        ff('-f','rawvideo','-pixel_format','bgra','-video_size','600x416','-i',
           OUT/'trace'/tag/'30000.bgra','-vf','format=rgb24','-frames:v','1',OUT/(dst+'.png'))
    for rule,frame in [('F2',4500),('F1',4500),('F0',30000)]:
        src=OUT/'trace'/rule/f'{frame}.bgra'
        if src.exists():
            ff('-f','rawvideo','-pixel_format','bgra','-video_size','600x416','-i',src,
               '-vf','scale=1558:1080:flags=bicubic,pad=1920:1080:180:0,format=rgb24',
               '-frames:v','1',MEDIA/f'{rule}.png')
    print(OUT/'index.html')


if __name__=='__main__':
    preview()
