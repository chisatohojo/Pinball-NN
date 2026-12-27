"""Offline preview with plain links as well as a local player."""
from phase21.render import OUT,read
from phase21.trial import RESULT


def preview():
    s=read(RESULT/'summary.json')
    choices=[('full','全編　1時間04分48秒'),('ending','最終落下の前後　28秒')]
    choices.extend((f'{i*10}m',f'{i*1000:,}万点　{m["time"]}') for i,m in enumerate(s['goals'],1))
    choices.append(('limits','F0・F1・F2　同時比較'))
    playlist=''.join(f'<a href="media/{k}.mp4">{title}</a>' for k,title in choices)
    balls=''.join(f'<tr><th>第{b["number"]}球</th><td>{b["duration"]}</td><td>{b["points"]:,}</td><td>{b["score"]:,}</td></tr>' for b in s['balls'])
    links=''.join(f'<a href="images/{k}.png">{title}</a>' for k,title in
                  [('record','最高点 2400×1664'),('record-1080','最高点 1080p'),('drain','最終落下直前'),
                   ('play','プレイ中'),('table','盤面 透過'),('ball','銀玉 透過'),('left','左フリッパー 透過'),('right','右フリッパー 透過')])
    links+=''.join(f'<a href="images/{i*10}m.png">{i*1000:,}万点</a>' for i in range(1,len(s['goals'])+1))
    template=(RESULT.parent/'preview.html').read_text(encoding='utf8')
    (OUT/'index.html').write_text(template.replace('@PLAYLIST@',playlist).replace('@BALLS@',balls)
                                 .replace('@IMAGES@',links),encoding='utf8')


if __name__=='__main__':preview()
