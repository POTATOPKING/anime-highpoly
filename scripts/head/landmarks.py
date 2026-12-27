"""Near-frontal face proposals from anime-face-detector 0.1.0. CPU only, local weights."""
import argparse,hashlib,json,os
from pathlib import Path
os.environ['HF_HUB_OFFLINE']='1'
import numpy as np
from PIL import Image
from anime_face_detector import LandmarkDetector

def candidates(pic,det,box,index,limit,conf):
    with Image.open(pic) as im:
        rgb=im.convert('RGBA')
        under=Image.new('RGBA',rgb.size,'white')
        under.alpha_composite(rgb)
        image=np.asarray(under.convert('RGB'))[:,:,::-1].copy()
    if box is None:
        raw=sorted(det._detect_faces(image),key=lambda q:-float(q[4]))
        if not raw: raise ValueError('No face. Provide a near-frontal crop via --box.')
        if index is None and len(raw)>1:
            raise ValueError('Choose --face (zero based, descending score) or --box: '+str([x.round(2).tolist() for x in raw]))
        box=raw[index or 0][:4]; origin='yolov3'
    else: origin='manual'
    x,y,u,v=map(float,box); w=u-x;h=v-y
    if not (min(w,h)>=12 and 0<(x+u)/2<image.shape[1] and 0<(y+v)/2<image.shape[0]):raise ValueError('invalid box in original image')
    boxes=np.asarray([[x+w*(a-c/2),y+h*(b-c/2),u+w*(a+c/2),v+h*(b+c/2)] for a,b,c in
        [(0,0,0),(.05,0,0),(-.05,0,0),(0,.05,0),(0,-.05,0),(0,0,.1),(0,0,-.1)]],'f')
    P=det.landmark_detector.detect(image,boxes)
    if P.shape!=(7,28,3) or not np.isfinite(P).all():raise ValueError('landmarks')
    med=np.median(P,0)
    delta=np.linalg.norm(P[:,:,:2]-med[:,:2],axis=2)
    points=[]
    for i,(xx,yy,c) in enumerate(med):
        peak=float(delta[:,i].max())
        risk=bool(peak>w*limit or c<conf or xx<0 or yy<0 or xx>=image.shape[1] or yy>=image.shape[0])
        points.append(dict(id=i,xy=[float(xx),float(yy)],score=float(c),max_shift_px=peak,review=risk))
    return dict(source=pic.name,sha256=hashlib.sha256(pic.read_bytes()).hexdigest(),size=list(image.shape[1::-1]),box_source=origin,
                thresholds=[limit,conf],boxes=boxes.tolist(),points=points,raw=P.tolist(),review=[q['id'] for q in points if q['review']],
                max_center_shift=float(np.linalg.norm(P[1:,:,:2]-P[0,:,:2],axis=2).max()),space='original_px_xy_down',approved=False)
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('image',type=Path);a.add_argument('output',type=Path)
    a.add_argument('--runtime',type=Path,default=Path(os.environ.get('ANIME_HEAD_RUNTIME','./runtime')))
    g=a.add_mutually_exclusive_group();g.add_argument('--box',nargs=4,type=float);g.add_argument('--face',type=int)
    a.add_argument('--drift',type=float,default=.025);a.add_argument('--score',type=float,default=.65)
    opt=a.parse_args()
    if opt.output.exists():a.error('output exists')
    auto=opt.box is None
    det=LandmarkDetector(opt.runtime/'hrnet.safetensors','yolov3' if auto else None,opt.runtime/'yolov3.safetensors' if auto else None,device='cpu')
    record=candidates(opt.image,det,opt.box,opt.face,opt.drift,opt.score)
    with opt.output.open('x',encoding='utf8') as h:json.dump(record,h,ensure_ascii=False,allow_nan=False,indent=1)
    print(record['box_source'],record['boxes'][0],'review',record['review'],'drift from center',record['max_center_shift'])
