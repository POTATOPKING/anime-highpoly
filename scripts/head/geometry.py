"""Numerical head tools. Millimetres, Z up, camera looks along +Y at zero yaw."""
from pathlib import Path
import json,sys,argparse
import numpy as np
from scipy.interpolate import RBFInterpolator
from scipy.optimize import least_squares
from scipy.ndimage import gaussian_filter1d
import trimesh
def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def save(p,d):
    with Path(p).open('x',encoding='utf8') as f:json.dump(d,f,allow_nan=False,ensure_ascii=False,indent=1)
def stats(x):
    a=np.abs(x)
    return dict(mean=float(a.mean()),p95=float(np.percentile(a,95)),max=float(a.max()))
def fade(p,lo,hi,blend):
    if np.any(np.asarray(lo)>=np.asarray(hi)) or min(blend)<=0:raise ValueError('invalid region')
    q=np.clip(1+np.minimum(p-lo,hi-p)/blend,0,1)
    return np.prod(q*q*(3-2*q),axis=1)
def rbf(mesh,c,target):
    orig=mesh['basis']
    P=np.array(c['source_mm'],float);Q=np.array(c['target_mm'],float)
    if P.ndim!=2 or P.shape[1]!=3 or Q.shape!=P.shape or not np.isfinite([P,Q]).all():raise ValueError('provide paired 3D coordinates')
    if not 5<=len(P)<=512:raise ValueError('use 5 to 512 independent 3D anchors')
    if np.linalg.matrix_rank(P-P.mean(0))<3 or len(np.unique(P,axis=0))<len(P):raise ValueError('duplicate or coplanar points')
    D=Q-P
    opt=dict(kernel=c.get('kernel','cubic'),degree=1,smoothing=float(c.get('smooth',0)))
    check=[]
    for i in range(len(P)):
        keep=np.arange(len(P))!=i
        if np.linalg.matrix_rank(P[keep]-P[keep].mean(0))<3:raise ValueError('leave-one-out singular, add non-coplanar points')
        r=RBFInterpolator(P[keep],D[keep],**opt)(P[i:i+1])[0]
        check.append(float(np.linalg.norm(r-D[i])))
    result=dict(recheck=np.argsort(check)[::-1][:3].tolist(),leave_one_out_mm=check)
    if c.get('confirmed') is not True:return result
    if not target:raise ValueError('provide --delta output.npz for confirmed pairs')
    lookup=orig.copy()
    if c.get("mirror_x"):lookup[:,0]=np.abs(lookup[:,0])
    W=fade(lookup,*map(np.asarray,c['bounds_mm']))
    T=RBFInterpolator(P,D,**opt)
    delta=np.zeros_like(orig); idx=np.where(W>0)[0]
    if not len(idx):raise ValueError('empty region')
    for i in range(0,len(idx),12000):
        ix=idx[i:i+12000]; delta[ix]=T(lookup[ix])*W[ix,None]
    if c.get("mirror_x"):delta[:,0]*=np.sign(orig[:,0])
    move=np.linalg.norm(delta,axis=1)
    if not np.isfinite(move).all() or move.max()>float(c['max_mm']):raise ValueError('outside configured deformation limit')
    F=mesh['faces'];tri=F[np.any(W[F]>0,axis=1)]
    def cross(p):
        a,b,d=p[tri].transpose(1,0,2)
        return np.cross(b-a,d-a)
    base=cross(orig);updated=cross(orig+delta)
    flips=int(((base*updated).sum(1)<=0).sum())
    if flips:raise ValueError(f'{flips} locally inverted or degenerate triangles')
    if Path(target).suffix!='.npz' or Path(target).exists():raise ValueError('new npz required')
    np.savez_compressed(target,delta_mm=delta,**{k:mesh[k] for k in ('signature','T','mm')})
    result.update(changed=int((move>1e-7).sum()),max_mm=float(move.max()),flips=flips)
    return result
def grid(mesh,p,axis,z,abscissa,ray):
    # Intersection of a triangular mesh with an axis-aligned plane. Use frontmost Y by default.
    normal=np.eye(3)[axis]; seg=trimesh.intersections.mesh_plane(mesh,normal,z*normal)
    if not len(seg):raise ValueError('missed mesh')
    k=2-axis; y=[]
    for u in abscissa:
        a,b=seg[:,0,:],seg[:,1,:]
        good=(a[:,k]>u)!=(b[:,k]>u)
        a,b=a[good],b[good]
        if len(a)==0:raise ValueError(f'gap at {u:.4f}, split section at eye and mouth openings')
        yy=a[:,1]+(u-a[:,k])*(b[:,1]-a[:,1])/(b[:,k]-a[:,k])
        y.append(float(yy.min() if ray=='front' else yy.max()))
    return np.array(y)
def mesh_of(d,field='evaluated'):
    return trimesh.Trimesh(vertices=d[field],faces=d['faces'],process=False)
def curvature(y,step,sigma):
    s=gaussian_filter1d(y,sigma/step)
    dy=np.gradient(s,step)
    return np.gradient(dy,step)/(1+dy*dy)**1.5
def sections(mesh,c,ref=None):
    m=mesh_of(mesh);old=mesh_of(ref) if ref is not None else None
    result={}
    for sec in c['sections']:
        begin,end,step=sec['range_mm'];X=np.arange(begin,end+.001*step,step)
        if len(X)<7 or step<=0:raise ValueError('section range')
        def extract(obj):
            val=grid(obj,None,{'x':0,'z':2}[sec['axis']],sec['at_mm'],X,sec.get('side','front'))
            return val,curvature(val,step,sec['sigma_mm'])
        Y,K=extract(m)
        r=dict(samples_mm=X.tolist(),depth_mm=Y.tolist(),curvature=K.tolist())
        if old is not None:
            A,B=extract(old);r['reference_mm']=A.tolist();r['depth_error']=stats(Y-A)
            r['curvature_error']=stats(K-B);signal=np.abs(K-B)
        else:signal=np.abs(K)
        peaks=np.where((signal[1:-1]>signal[:-2])&(signal[1:-1]>=signal[2:]))[0]+1
        r['inspect_mm']=[float(X[i]) for i in sorted(peaks,key=lambda i:-signal[i])[:5] if signal[i]>1e-7]
        result[sec['name']]=r
    return result
def contours(d,keys,observations):
    # Horizontal rays through mesh edges at each specified Z. Recompute farthest edge per view.
    p=d['basis'];f=d['faces']
    side=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]])
    changes=np.stack([d['d_'+k] for k in keys],2)
    low=np.minimum(p[side[:,0],2],p[side[:,1],2])
    high=np.maximum(p[side[:,0],2],p[side[:,1],2])
    reach=np.abs(changes[:,2,:]).sum(1);pad=np.maximum(reach[side[:,0]],reach[side[:,1]])
    samples=[]
    for z in sorted(set(row['z'] for row in observations)):
        E=side[(low-pad<=z)&(high+pad>=z)]
        E=np.unique(np.sort(E,axis=1),axis=0)
        pts=p[E];moves=changes[E]
        rows=[r for r in observations if r['z']==z]
        theta=np.radians([r['angle'] for r in rows])
        dirs=np.array([np.cos(theta),-np.sin(theta)])*np.array([r.get('side',1) for r in rows])
        samples.append((z,pts,moves,dirs,rows))
    order=sum([s[-1] for s in samples],[])
    def measure(x):
        spans=[]
        for z,pts,moves,dirs,rows in samples:
            a,b=(pts+moves@x).transpose((1,0,2))
            hit=(a[:,2]>z)!=(b[:,2]>z)
            a,b=a[hit],b[hit]
            if not len(a):raise ValueError('contour outside head')
            q=a[:,:2]+(b-a)[:,:2]*((z-a[:,2])/(b[:,2]-a[:,2]))[:,None]
            spans.extend((q@dirs).max(0))
        return np.array(spans)
    return order,measure
def solve(d,c):
    names=c['controls']
    if not names or len(set(names))!=len(names) or not set(names)<=set('jaw taper projection length cheek nose mouth smile'.split()):raise ValueError('use unique facial shape controls')
    if any(r.get('side',1) not in (-1,1) for r in c['samples']):raise ValueError('invalid side')
    order,measure=contours(d,names,c['samples'])
    y=np.array([r['u'] for r in order]);w=np.array([r.get('weight',1.) for r in order])
    test=np.array([bool(r.get('holdout',False)) for r in order])
    used=(~test)&(w>0)
    if len(set(r['angle'] for r,m in zip(order,used) if m))<2 or (w<0).any():raise ValueError('two positive-weight training angles required')
    init=np.array([c.get('initial',{}).get(n,0.) for n in names])
    def residual(x):
        return np.r_[((measure(x)-y)*np.sqrt(w))[used],x*float(c.get('prior',.02))]
    fit=least_squares(residual,init,bounds=(-1,1),loss='soft_l1',f_scale=c.get('tolerance_mm',.25),max_nfev=60)
    if not fit.success:raise ValueError(fit.message)
    out=dict(preset=dict(zip(names,fit.x.tolist())),train=int(used.sum()),held=int(test.sum()))
    for k,v in [('before',init),('after',fit.x)]:
        e=measure(v)-y;out[k]=dict(fit_mm=stats(e[used]),per_view={str(t):stats(e[[r['angle']==t for r in order]]) for t in sorted(set(r['angle'] for r in order))})
        if test.any():out[k]['held_mm']=stats(e[test])
    return out
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('mode',choices=['rbf','solve','sections']);a.add_argument('mesh');a.add_argument('config');a.add_argument('report')
    a.add_argument('--delta');a.add_argument('--reference');a.add_argument('--preset')
    args=a.parse_args()
    if Path(args.report).exists():a.error('new report required')
    d=np.load(args.mesh,allow_pickle=False);c=read(args.config)
    if args.mode=='rbf':result=rbf(d,c,args.delta)
    if args.mode=='solve':
        result=solve(d,c)
        if args.preset:save(args.preset,result['preset'])
    if args.mode=='sections':
        result=sections(d,c,np.load(args.reference,allow_pickle=False) if args.reference else None)
    save(args.report,result)
