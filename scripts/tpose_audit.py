"""Screen five T-pose sheets for clipping or an inconsistent extended-arm band. Requires Pillow and numpy."""
from pathlib import Path
import sys, json, hashlib
import numpy as np
from PIL import Image
def run(files, cols=4):
    if len(files)!=5 or cols not in (1,2,3,4,6,12):
        raise ValueError('Supply 2 twelve-view grids, then clay, depth, ink triptychs. --cols must divide 12.')
    rows=[];flags=[]
    for i,path in enumerate(files):
        with Image.open(path) as im:
            a=np.asarray(im.convert('RGBA'))
        h,w=a.shape[:2]
        count=12 if i<2 else 3
        c=cols if i<2 else 3
        checks=[]
        for j in range(count):
            v,u=divmod(j,c)
            q=a[round(v*h/(count//c)):round((v+1)*h/(count//c)),round(u*w/c):round((u+1)*w/c)]
            mask=(q[:,:,3]>100)&((q[:,:,:3].max(2)>20) if i==3 else (q[:,:,:3].min(2)<191))
            yy,xx=np.where(mask)
            f=[];r=dict(angle=j*30 if i<2 else j*90,flags=f)
            if not xx.size:f.append('empty')
            else:
                H=yy.max()-yy.min()+1;W=xx.max()-xx.min()+1
                if min(xx.min(),yy.min(),mask.shape[0]-1-yy.max(),mask.shape[1]-1-xx.max())<1:f.append('border')
                if r['angle'] in [0,180]:
                    # Find the projected outstretched tips, not the hem or the headpiece.
                    y,x=np.where(mask & (np.arange(len(mask))[:,None]>=yy.min()+.105*H)&(np.arange(len(mask))[:,None]<yy.min()+.405*H))
                    if not x.size:f.append('missing_upper_body')
                    else:
                        span=int(np.ptp(x)+1)
                        l=float(np.median(y[x<=x.min()+.024*H]));rr=float(np.median(y[x>=x.max()-.024*H]))
                        r.update(upper_width_over_height=round(span/H,4),left_y=round((l-yy.min())/H,4),right_y=round((rr-yy.min())/H,4))
                        if span/H<.65 or abs(l-rr)/H>.04:f.append('arm_span_or_level')
            if f:flags.append([i+1,j,f])
            checks.append(r)
        rows.append(dict(file=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),cells=checks))
    return dict(pose='TPOSE',plates=rows,review=flags,user_approved=False,scope='Screen only. Manually check identity, wearable accessories, empty hands, individual fingers and turn order.')
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('sheets',type=Path,nargs=5)
    p.add_argument('--cols',type=int,default=4)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    r=run(a.sheets,a.cols)
    a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2),'utf8')
    print('review:',r['review'],'user_approved:',False)
    sys.exit(2 if r['review'] else 0)
