"""Orthographic artwork to editable sweeps. Plain Python, NumPy, OpenCV and SciPy."""
import argparse, json, hashlib, math
from pathlib import Path
import cv2 as cv
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter1d
def unit(a):
    return a / np.maximum(1.e-9,np.linalg.norm(a,axis=-1,keepdims=True))
def pixel(path):
    a=cv.imdecode(np.fromfile(str(path),np.uint8),cv.IMREAD_COLOR)
    if a is None:raise ValueError(str(path))
    return a
def put(path,img):
    cv.imencode('.png',img)[1].tofile(str(path))
def station(P):
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]
    if not np.all(np.diff(d)>1.e-6):raise ValueError('duplicate rail station')
    return d/d[-1]
def sample(a,xy):
    return cv.remap(a,xy.astype('f'),None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
def layers(img,view):
    mask=np.zeros(img.shape[:2],np.uint8)
    for key,v in [('include',255),('exclude',0)]:
        for poly in view.get(key,[]):cv.fillPoly(mask,[np.int32(poly)],v)
    if 'mask' in view:
        other=cv.imdecode(np.fromfile(str(view['mask']),np.uint8),0)
        if other is None or other.shape!=mask.shape:raise ValueError('mask shape')
        mask=np.minimum(mask if 'include' in view else 255,other)
    if 'min_rg' in view:
        b,g,r=cv.split(img.astype('f'))
        ok=((r-b>=view['min_rg'])&(r>65)).astype('uint8')*255
        mask=cv.bitwise_and(mask,cv.morphologyEx(ok,cv.MORPH_CLOSE,np.ones((5,5),'uint8')))
    if not mask.any():raise ValueError('empty hair mask')
    L=cv.cvtColor(img,cv.COLOR_BGR2GRAY).astype('f')
    L=cv.GaussianBlur(L,(0,0),1.25)
    gx=cv.Sobel(L,cv.CV_32F,1,0);gy=cv.Sobel(L,cv.CV_32F,0,1)
    xx,yy,xy=[cv.GaussianBlur(q,(0,0),3) for q in (gx**2,gy**2,gx*gy)]
    angle=.5*np.arctan2(2*xy,xx-yy)
    tensor=np.stack((np.cos(angle),np.sin(angle)),axis=2)
    confidence=np.sqrt((xx-yy)**2+4*xy**2)/(xx+yy+240.)
    ridge=cv.GaussianBlur(L,(0,0),4)-L
    contrast=np.clip(np.abs(ridge)/10,0,1)
    strength=np.maximum(np.maximum(contrast,.45*confidence),np.clip(np.hypot(gx,gy)/95,0,1))
    return mask,tensor,confidence,strength
def trace(field,seed,radius):
    """Minimum-cost path in oriented strips, with fixed endpoints and slope penalty."""
    mask,tensor,conf,strength=field
    u=station(seed);n=max(32,int(np.linalg.norm(np.diff(seed,axis=0),axis=1).sum()/2))
    t=np.linspace(0,1,n)
    base=CubicSpline(u,seed,bc_type='natural')(t)
    tan=unit(np.gradient(base,axis=0));N=tan[:,::-1]*[-1,1]
    k=np.arange(-radius,radius+1);pts=base[:,None]+k[None,:,None]*N[:,None]
    a=sample(tensor,pts); align=np.sum(a*N[:,None],axis=-1)**2
    valid=sample(mask,pts)/255.; c=sample(conf,pts)
    cost=.62*(k[None]/radius)**2-1.12*valid*align*sample(strength,pts)+.95*(1-align)*c*valid+.65*(1-valid)
    cost[[0,-1]]+=k*k*100
    d=cost[0];pred=[];tr=.17*(k[:,None]-k[None])**2
    for row in cost[1:]:
        f=d[:,None]+tr;pred.append(f.argmin(axis=0));d=f.min(axis=0)+row
    ind=[int(d.argmin())]
    for p in reversed(pred):ind.append(p[ind[-1]])
    delta=gaussian_filter1d(k[ind[::-1]].astype(float),2.5)*np.minimum(1,np.sin(np.pi*t)*8)
    return base+delta[:,None]*N,dict(shift=float(abs(delta).mean()),coverage=float((sample(mask,(base+delta[:,None]*N)[:,None])>127).mean()))
def calibrate(p,v):
    return (p-np.asarray(v['pivot']))*np.asarray(v['scale'])+np.asarray(v['target'])
def project(P,key):
    if key=='F':return P[:,[0,2]]
    if key=='S':return P[:,[1,2]]
    if key=='B':return P[:,[0,2]]*[-1,1]
    raise ValueError(key)
def main(spec,output):
    cfg=json.loads(spec.read_text(encoding='utf-8-sig'));output.mkdir(exist_ok=True,parents=True)
    assets={};source={}
    for key,v in cfg['views'].items():
        src=spec.parent/v['source'];pic=pixel(src)
        x,y,w,h=v['crop'];mag=v.get('zoom',1)
        if min(x,y)<0 or x+w>pic.shape[1] or y+h>pic.shape[0]:raise ValueError('crop')
        img=cv.resize(pic[y:y+h,x:x+w],(w*mag,h*mag),interpolation=cv.INTER_CUBIC)
        if v.get('mask'):v['mask']=spec.parent/v['mask']
        layer=layers(img,v);put(output/(key+'_mask.png'),layer[0])
        tint=np.where((layer[0]>0)[:,:,None],img,.42*img+40).astype('uint8')
        assets[key]=(v,layer,tint)
        source[key]=dict(path=src.name,sha256=hashlib.sha256(src.read_bytes()).hexdigest(),crop=v['crop'],zoom=mag)
    rows=[];paths={};ts=np.linspace(0,1,65)
    for lock in cfg['locks']:
        name=lock['id']
        if name in paths:raise ValueError(name)
        paths[name]={};obs=[]
        for ob in lock['paths']:
            key=ob['view'];v,a,overlay=assets[key]
            P=np.array(ob['seed'],dtype=float)
            if (P<0).any() or (P>=overlay.shape[1::-1]).any():raise ValueError(name+' off plate')
            track,rec=trace(a,P,int(ob.get('radius',8)))
            crv=calibrate(track,v)
            # Local 2-D coordinates are relative to optical centre, +V downward.
            q=CubicSpline(station(crv),crv)(ts)
            paths[name][key]=dict(pixel=track.round(3).tolist(),fit=q.round(3).tolist(),**rec)
            colour=((0,125,226),(152,60,165),(124,109,0),(160,77,34))[len(rows)%4]
            cv.polylines(overlay,[np.rint(track).astype('i')],False,colour,1,cv.LINE_AA)
            cv.circle(overlay,tuple(np.rint(P[-1]).astype('i')),2,colour,-1,cv.LINE_AA)
            obs.append((key,q,ob.get('weight',1)))
        key,q,_=obs[0]
        # Missing depth must be supplied explicitly, usually from an approved scalp/guide.
        z=np.array(lock['profile'],float)
        if z.ndim!=2 or z.shape[1]!=4 or not (z[:,1:3]>0).all():raise ValueError(name+' profile')
        dep,width,thick,yaw=PchipInterpolator(np.linspace(0,1,len(z)),z)(ts).T
        if key=='S':pt=np.c_[dep,q[:,0],q[:,1]]
        else:pt=np.c_[q[:,0]*(1 if key=='F' else -1),dep,q[:,1]]
        checks={}
        for key,Q,w in obs[1:]:
            j=1 if key=='S' else 0
            if (obs[0][0]=='S')==(j==1):raise ValueError('add an orthogonal observation')
            w=float(w)
            if not 0<=w<=1:raise ValueError('weight')
            # Compare at equal projected altitudes on descending sections.
            alt=np.maximum.accumulate(Q[:,1])
            keep=np.r_[True,np.diff(alt)>.01]
            if sum(keep)<3:raise ValueError('use descending roots')
            px=np.interp(pt[:,2],alt[keep],Q[keep,0])*(-1 if key=='B' else 1)
            weight=w*np.clip((pt[:,2]-alt[0])/35,0,1)*np.clip((alt[-1]-pt[:,2]+55)/55,0,1)
            checks[key]=round(float(np.max(abs((px-pt[:,j])*weight))),3)
            pt[:,j]+=(px-pt[:,j])*weight
        smooth=gaussian_filter1d(pt,2.75,axis=0,mode='nearest')
        mix=np.minimum(1,np.sin(ts*np.pi)*8)[:,None];pt=pt+(smooth-pt)*mix
        # Artist corrections are explicit, after measurement; retain unedited traces for audit.
        for edit in lock.get('edits',[]):
            values=np.asarray(edit['values'],float)
            if len(values)<2 or values.shape[1]!=5:raise ValueError('dx dy dv width_factor thickness_factor')
            a,b,d,r,h=PchipInterpolator(np.linspace(0,1,len(values)),values)(ts).T
            pt+=np.c_[a,b,d];width*=r;thick*=h
        if lock.get('edits'):
            # Keep endpoints, suppress kinks from local edits before constructing section frames.
            pad=np.vstack([2*pt[0]-pt[10:0:-1],pt,2*pt[-1]-pt[-2:-12:-1]])
            pt=gaussian_filter1d(pad,3.45,axis=0)[10:-10]
        scale=float(cfg['units_per_pixel'])
        if scale<=0:raise ValueError('scale')
        data=dict(id=name,group=lock['group'],style=lock.get('style','blade'),detail=lock.get('detail',1),material=lock.get('material',0),seed=lock.get('seed',len(rows)+101),references=list(paths[name]),correction=checks,
            center=(pt*[scale,scale,-scale]+cfg['origin']).round(7).tolist(),width=(width*scale).round(7).tolist(),thickness=(thick*scale).round(7).tolist(),yaw=yaw.round(4).tolist(),settings=lock.get('settings',{}))
        rows.append(data)
    for key,(v,a,overlay) in assets.items():put(output/(key+'_lines.png'),overlay)
    for file,content in [('Flow',dict(sources=source,paths=paths)),('Sweeps',dict(locks=rows,scale=cfg['units_per_pixel']))]:
        (output/(file+'.json')).write_text(json.dumps(content,ensure_ascii=False,separators=(',',':')),encoding='utf8')
    print('locks',len(rows),'paths',sum(map(len,paths.values())))
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('spec',type=Path);ap.add_argument('out',type=Path)
    args=ap.parse_args();main(args.spec,args.out)
