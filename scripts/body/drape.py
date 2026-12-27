"""Structured garment panels. Units are metres. Local/global implicit mass-spring relaxation.
Open sheets and tubes use shared seam vertices. Fold control and one-sided proxy support are explicit.
"""
import numpy as np
from scipy.sparse import diags,coo_matrix
from scipy.sparse.linalg import splu
from scipy.ndimage import map_coordinates

def sample(grid,shape,closed):
    """Bicubic interpolation. Wrap only the circumference, never the vertical direction."""
    r,c=grid.shape[:2];n,m=shape
    g=np.pad(grid,((0,0),(4,4),(0,0)),mode='wrap' if closed else 'edge')
    u,v=np.meshgrid(np.linspace(0,r-1,n),np.linspace(0,c if closed else c-1,m,endpoint=not closed)+4,indexing='ij')
    return np.stack([map_coordinates(a,[u,v],order=3,mode='nearest') for a in g.transpose(2,0,1)],axis=2)
def length(x):
    return np.linalg.norm(x,axis=-1)
def diff(A,closed):
    return np.diff(A,axis=1,append=A[:,:1]) if closed else np.diff(A,axis=1)
def normals(mesh,closed):
    a=np.roll(mesh,-1,axis=1)-np.roll(mesh,1,axis=1) if closed else np.gradient(mesh,axis=1)
    v=np.cross(np.gradient(mesh,axis=0),a)
    return v/np.maximum(length(v)[:,:,None],1.e-10)
def paper(support,closed,gores,ease,drop):
    """Return one representative gore as a grid of 2D rest coordinates; duplicate per gore."""
    n,c=support.shape[:2];m=c if closed else c-1
    if m%gores or min(drop,*ease)<=0:raise ValueError('Bad panel dimensions')
    widths=length(diff(support,closed)).sum(axis=1)*np.interp(np.linspace(0,1,n),np.linspace(0,1,len(ease)),ease)/gores
    w=m//gores
    rise=np.median(length(np.diff(support,axis=0)),axis=1)*drop
    y=np.broadcast_to(np.r_[0,rise.cumsum()][:,None],(n,w+1))
    x=widths[:,None]*np.linspace(-.5,.5,w+1)
    return np.stack((x,y),axis=-1)

def relax(start,support,pattern,closed,pinned,normal,*,stretch=45.,shear=8.,bend=.032,density=.19,hold=480.,gap=.003,steps=48,dt=1/100,iterations=5):
    if min(stretch,shear,bend,density,hold,dt)<=0 or min(iterations,steps)<1:raise ValueError('Invalid material or time settings')
    n,m=start.shape[:2];N=n*m;ids=np.arange(N).reshape(n,m)
    if not np.asarray(pinned).any():raise ValueError('Anchor at least one seam')
    cols=m if closed else m-1;nc=pattern.shape[1]-1
    if cols%nc or pattern.shape[0]!=n:raise ValueError('Pattern resolution mismatch')
    repeats=cols//nc
    def tile(a):return np.tile(a,(1,repeats))
    a,b,c,d=[pattern[:-1,:-1],pattern[:-1,1:],pattern[1:,:-1],pattern[1:,1:]]
    width=tile(length(np.diff(pattern,axis=1)))
    height=tile(length(a-c))
    if not closed:height=np.c_[height,length(b[:,-1]-d[:,-1])]
    right=np.roll(ids,-1,axis=1)[:,:cols];left=ids[:,:cols]
    edge=[];spring=[];rest=[]
    def connect(i,j,l,k):
        assert i.shape==j.shape==l.shape
        edge.append(np.stack([i.ravel(),j.ravel()],axis=1));spring.append(np.full(i.size,k));rest.append(l.ravel())
    connect(left,right,width,stretch);connect(ids[:-1],ids[1:],height,stretch)
    connect(left[:-1],right[1:],tile(length(a-d)),shear)
    connect(right[:-1],left[1:],tile(length(b-c)),shear)
    e=np.concatenate(edge);k=np.concatenate(spring);L=np.concatenate(rest)
    if min(L)<1e-7:raise ValueError('Degenerate pattern')
    def matrix(idx,values):
        count=len(idx)
        return coo_matrix((np.tile(values,count),(np.repeat(np.arange(count),len(values)),idx.ravel())),shape=(count,N)).tocsr()
    D=matrix(e,[1.,-1.])
    u=ids if closed else ids[:,1:-1]
    K=matrix(np.vstack([np.stack([u-1+(u%m==0)*m,u,u+1-(u%m==m-1)*m],axis=-1).reshape(-1,3),
                         np.stack([ids[:-2],ids[1:-1],ids[2:]],axis=-1).reshape(-1,3)]),[1.,-2.,1.])
    # Mass lumped from flat pattern area.
    area=tile((length(b-a)+length(d-c))*.5*(c[:,:,1]-a[:,:,1]))
    ma=np.zeros(N)
    for i in (left[:-1],right[:-1],left[1:],right[1:]):np.add.at(ma,i.ravel(),.25*area.ravel()*density)
    x=start.reshape(-1,3).copy();X=x.copy();ref=support.reshape(-1,3);nv=normal.reshape(-1,3)
    pin=pinned.ravel().astype(bool);idx=np.where(~pin)[0]
    inertia=ma/dt**2
    W=D.T@diags(k);Q=bend*(K.T@K)
    H=W@D+Q+diags(inertia+hold*ma)
    solver=splu(H[idx][:,idx].tocsc())
    force=ma[:,None]*[0,0,-9.81]+(hold*ma)[:,None]*X+Q@ref
    fc=force[idx]-H[idx][:,pin]@X[pin]
    vel=np.zeros_like(x);trace=[]
    def energy(p):return float(np.sum(k*(length(D@p)-L)**2)*.5)
    for t in range(steps):
        old=x.copy();rhs=fc+(inertia[:,None]*(x+dt*.72*vel))[idx]
        for j in range(iterations):
            q=D@x;proj=q*(L/np.maximum(length(q),1.e-10))[:,None]
            x[idx]=solver.solve(rhs+(W@proj)[idx])
            dmin=np.einsum('ij,ij->i',x-ref,nv)
            x+=nv*np.where(pin,0,np.maximum(-gap-dmin,0))[:,None]
        vel=(x-old)/dt
        trace.append([t+1,energy(x),float(length(x-old).max()*1000)])
        if t>=55 and max(r[-1] for r in trace[-8:])<.025:break
    if not np.isfinite(x).all():raise ValueError('Unstable solve')
    moved=length(x-X)*1000
    return x.reshape(start.shape),dict(vertices=N,springs=len(e),hard_pins=int(pin.sum()),start_energy=energy(X),
       pin_max_mm=float(moved[pin].max()),rms_move_mm=float(np.sqrt((moved**2).mean())),max_move_mm=float(moved.max()),
       trace_step_elastic_J_max_step_mm=trace,rest_area_m2=float(area.sum()))
