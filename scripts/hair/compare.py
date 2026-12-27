"""Compare the rendered envelope with an orthographic plate, before and after.
Only for white or transparent backgrounds. Include accessories if present.
"""
import argparse,json
from pathlib import Path
import cv2 as cv
import numpy as np
from scipy.ndimage import median_filter
def read(file):
    img=cv.imdecode(np.fromfile(str(file),np.uint8),cv.IMREAD_UNCHANGED)
    if img is None:raise ValueError(file)
    return img
def foreground(im,threshold):
    if im.ndim==2:return im>127
    if im.shape[-1]==4 and im[0,0,-1]<10:return im[:,:,-1]>128
    return np.min(im[:,:,:3],axis=2)<threshold
def span(binary):
    if not binary.any():raise ValueError('empty row')
    return np.flatnonzero(binary)[[0,-1]]
def stats(a):
    return dict(mean=round(float(np.mean(a)),3),median=round(float(np.median(a)),3),p90=round(float(np.percentile(a,90)),3))
def main(config,prior,current,out):
    obj=json.loads(config.read_text(encoding='utf8'))
    spec=json.loads((config.parent/obj['design']).read_text(encoding='utf8'))
    result={'units':'canonical projection px','detail':{},'summary':{}}
    for key,c in obj['test'].items():
        v=spec['views'][key];x,y,w,h=v['crop'];mag=v['zoom']
        im=read(config.parent/v['source'])[y:y+h,x:x+w,:3]
        im=cv.resize(im,(w*mag,h*mag),interpolation=cv.INTER_CUBIC)
        if 'mask' in c:ref=read(config.parent/c['mask'])>127
        else:
            ref=(np.ptp(im.astype(float),axis=-1)>c.get('chroma',12))|(np.max(im[:,:,:3],axis=-1)<c.get('ink',181))
        if ref.shape!=im.shape[:2]:raise ValueError('bad reference mask')
        eye=np.array(v['pivot']);scale=np.broadcast_to(np.asarray(v['scale']),(2,));target=np.array(v['target'])
        renders=[read(p.parent/(p.name+c['view']+'.png')) for p in [prior,current]]
        if renders[0].shape!=renders[1].shape:raise ValueError('match render settings')
        masks=[foreground(pic,c.get('white',245)) for pic in renders]
        ratio=renders[0].shape[1]/obj['image_width'];o=np.array(obj['origin'])
        left,right=c.get('sides',[True,True]);check=np.array([left,right],dtype=bool)
        samples=[]
        for j in range(*c['rows']):
            idx=round(((j-eye[1])*scale[1]+target[1]+o[1])*ratio)
            if not 0<=idx<len(masks[0]):raise ValueError('row outside render')
            a=(span(ref[j])-eye[0])*scale[0]+target[0]
            b,d=[span(m[idx])/ratio-o[0] for m in masks]
            samples.append([j,*a,*b,*d])
        r=np.array(samples);r[:,1:]=median_filter(r[:,1:],size=(3,1))
        result['detail'][key]=r.round(3).tolist()
        err=[abs(r[:,k:k+2]-r[:,1:3])[:,check] for k in (3,5)]
        result['summary'][key]=dict(samples=int(err[0].size),before=stats(err[0]),after=stats(err[1]))
    out.write_text(json.dumps(result,indent=1),encoding='utf8')
    print(result['summary'])
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('config','prior','current','out'):ap.add_argument(n,type=Path)
    main(**vars(ap.parse_args()))
