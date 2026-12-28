"""Find suspicious stills or lost highlights for review, taking overpasses into account."""
import csv
import numpy as np
from phase25 import LOG,BASE,ROOT,save,read


def intervals(mask):
    borders=np.diff(np.r_[0,mask,0])
    return sorted([(int(b-a),int(a)) for a,b in zip(np.where(borders==1)[0],np.where(borders==-1)[0])],reverse=True)


def classify():
    scan=np.load(ROOT/'scan.npz')
    peak=scan['peak']
    mask=np.fromfile(BASE/'out23/aligned.pack',dtype=np.uint8,count=730*940).reshape(940,730)
    seen=np.zeros(len(peak),bool)
    moving=seen.copy()
    roof=seen.copy()
    floor=seen.copy()
    spinner=seen.copy()
    drain=seen.copy()
    with (LOG/'balls.csv').open() as f:
        for row in csv.DictReader(f):
            i=(int(row['tick'])-1)//2
            half=(int(row['id'])-99)//2
            x=(int(row['x'])+half)*2
            y=(int(row['y'])+half)*2
            seen[i]=True
            if i and seen[i-1]:moving[i]=(x-px)**2+(y-py)**2>=16
            px,py=x,y
            floor[i]=bool(int(row['floor_overlap']))
            spinner[i]=(65<=x/2<=86 and 103<=y/2<=117) or (243<=x/2<=268 and 129<=y/2<=149)
            drain[i]=y>=830
            if row['group']=='1' and 0<=x<730 and 0<=y<940:roof[i]=bool(mask[y,x])
    low=seen&(peak<145)
    detail={}
    still=scan['change']<.01
    occluded=roof|spinner|drain
    for k,v in dict(sheltered=low&roof,spinner=low&spinner,drain=low&drain,review=low&~occluded,still=still,
                    visible_still=still&moving&~occluded,still_no_ball=still&~seen,
                    moving_still=moving&(scan['change']<.01),floor_low=low&floor&~roof).items():
        spans=intervals(v)
        detail[k]=dict(frames=int(v.sum()),spans=len(spans),longest=spans[:8])
    print(detail)
    save(ROOT/'motion.json',detail)


if __name__=='__main__':classify()
