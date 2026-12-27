"""Edit explicit hair sweeps without overwriting the artwork or the first fitting.
Lengths in scene units. Positive Z points up. Input is the output of trace.py.
"""
import argparse,copy,json
from pathlib import Path
import numpy as np
from scipy.interpolate import CubicSpline,PchipInterpolator

def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))
def spline(values,t):
    a=np.asarray(values,float)
    if a.ndim==0:return a
    if a.ndim!=1 or len(a)<2:raise ValueError('scalar or at least two knots')
    return PchipInterpolator(np.linspace(0,1,len(a)),a)(t)
def stroke(L):
    c=np.asarray(L['center']);v=np.diff(c,axis=0);n=np.linalg.norm(v,axis=1)
    if n.min()<1e-7:raise ValueError('coincident stations '+L['id'])
    if not np.isfinite(np.c_[c,L['width'],L['thickness'],L['yaw']]).all():raise ValueError(L['id'])
    if np.min([L['width'],L['thickness']])<=0:raise ValueError('zero radius '+L['id'])
    v=v/n[:,None];theta=np.arccos(np.clip(np.sum(v[1:]*v[:-1],axis=1),-1,1))
    mid=slice(len(c)//4,3*len(c)//4+1)
    return dict(mid_width=float(np.mean(L['width'][mid])*2),mid_thickness=float(np.mean(L['thickness'][mid])*2),
                length=float(n.sum()),max_turn_deg=float(np.degrees(theta).max()),tip=c[-1].tolist())
def revise(data,plan):
    updated=copy.deepcopy(data);rows={k['id']:k for k in updated['locks']}
    if len(rows)!=len(updated['locks']):raise ValueError('duplicate input ids')
    changed={};sets={}
    for op in plan['adjustments']:
        extra=set(op)-{'ids','name','rail','width','thickness','yaw_offset','shift','preserve_tip'}
        if extra:raise ValueError(str(extra))
        if not op['ids'] or len(set(op['ids']))!=len(op['ids']):raise ValueError('check ids')
        sets.setdefault(op['name'],[]).extend(op['ids'])
        for key in op['ids']:
            L=rows[key];before=stroke(L);n=len(L['center']);t=np.linspace(0,1,n)
            changed.setdefault(key,dict(before=before))
            if 'rail' in op:
                # x,y,z, width radius, height radius, unwrapped azimuth in degrees.
                p=np.asarray(op['rail'],float)
                if p.ndim!=2 or len(p)<3 or p.shape[1]!=6:raise ValueError('rail requires three or more stations of six values')
                if op.get('preserve_tip',True):p[-1,:3]=L['center'][-1]
                chord=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p[:,:3],axis=0),axis=1))]
                if not (np.diff(chord)>1e-7).all():raise ValueError('duplicate guide')
                s=chord/chord[-1]
                # Natural cubic for the spine. Avoid radius overshoot at the tip.
                L['center']=CubicSpline(s,p[:,:3],bc_type='natural')(t).round(7).tolist()
                for i,q in enumerate(['width','thickness','yaw']):
                    L[q]=PchipInterpolator(s,p[:,i+3])(t).round(7).tolist()
            if 'shift' in op:
                a=np.asarray(op['shift'],float)
                if a.ndim!=2 or a.shape[1]!=3:raise ValueError('XYZ offsets')
                if op.get('preserve_tip',True):a[-1]=0
                d=CubicSpline(np.linspace(0,1,len(a)),a,bc_type='natural')(t)
                L['center']=(np.asarray(L['center'])+d).round(7).tolist()
            for q in ['width','thickness']:
                if q in op:L[q]=(np.array(L[q])*spline(op[q],t)).round(7).tolist()
            if 'yaw_offset' in op:L['yaw']=(np.array(L['yaw'])+spline(op['yaw_offset'],t)).round(4).tolist()
            changed[key]['after']=stroke(L)
    summary={}
    for name,keys in sets.items():
        keys=sorted(set(keys))
        summary[name]={q:[float(np.mean([changed[k][side][q] for k in keys])) for side in ['before','after']] for q in ('mid_width','mid_thickness','max_turn_deg')}
        summary[name]['count']=len(keys)
    return updated,dict(units='scene units, full section diameters averaged uniformly per lock over middle stations',groups=summary,locks=changed)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('source','plan','destination','report'):ap.add_argument(k,type=Path)
    a=ap.parse_args()
    if set([a.source.resolve(),a.plan.resolve()]) & set([a.destination.resolve(),a.report.resolve()]) or a.destination.resolve()==a.report.resolve():raise ValueError('distinct output files required')
    out,rep=revise(read(a.source),read(a.plan))
    a.destination.write_text(json.dumps(out,ensure_ascii=False,separators=(',',':')),encoding='utf8')
    a.report.write_text(json.dumps(rep,ensure_ascii=False,indent=1),encoding='utf8')
    print('Refined',len(rep['locks']),'of',len(out['locks']))
