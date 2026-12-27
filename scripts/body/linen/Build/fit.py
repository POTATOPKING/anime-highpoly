"""Generate calibrated garment panels from the V14 block; run in ordinary Python."""
from pathlib import Path
import numpy as np,json,sys
from scipy.ndimage import gaussian_filter
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from controls import offsets,B,F
from drape import sample,normals,paper,relax,length
d=Path(__file__).resolve().parent.parent
cfg=json.loads((d/'Data/Patterns.json').read_text(encoding='utf-8-sig'));z=np.load(d/'Data/Block.npz')
M=.23
adapt='--adapt' in sys.argv
params=json.loads((d/'Data/Controls.json').read_text(encoding='utf-8-sig'))
def to_fit(k,Y):
    if not adapt:return Y
    role={'bib':'bib','shell':'skirt','tierA':'tier1','tierB':'tier2','sleeveL':'arm','sleeveR':'arm'}[k]
    out=Y.copy()
    for key,off in offsets(Y.reshape(-1,3),role):
        out+=off.reshape(Y.shape)*params.get(key,0.)
    return out
S,C=np.sin,np.cos
def g(x,w):return np.exp(-(x/w)**2)
def ease(x):
 x=np.clip(x,0,1);return x*x*(3-2*x)
def prepare(k,p):
 n,m=p.shape[:2];closed=k!='bib';t,a=np.meshgrid(np.linspace(0,1,n),np.linspace(0,1 if not closed else 2*np.pi,m,endpoint=not closed),indexing='ij')
 def sm(i,j):return gaussian_filter(p,(i,j,0),mode=('nearest','wrap' if closed else 'nearest','nearest'))
 gain=S(t*np.pi)**.75
 if k=='bib':
    # Smooth out parallel horizontal bands. Re-tension from both upper corners.
    u=2*a-1;v=np.abs(u);edge=ease((1-v)/.20)*ease(t/.13)*ease((1-t)/.16)
    support=p+(sm(8,5)-p)*edge[:,:,None]*.96
    normal=normals(support,False)
    T=(.73-v*.54);fold=(.026*g(t-T,.071)-.018*g(t-T-.086,.046))*(.76+.24*S(u*5+.8))
    fold+=.021*g(t-.26+.18*v,.038)-.015*g(t-.31+.2*v,.041)
    fold+=.033*g(v-.8+.68*t,.112)*g(t-.33,.31)-.017*g(v-.68+.67*t,.055)*g(t-.31,.24)
    start=support+normal*(edge*(.009+fold*.48))[:,:,None]
    finish=normal*(edge*(fold*.82+.003*S(13*u+2.8*t)))[:,:,None]
    gate=edge
 elif k.startswith('sleeve'):
    sign=-1 if k.endswith('L') else 1
    support=sm(2.8,3.7)
    support+=(p-support)*(.13+.87*(1-ease(t/.17)*ease((1-t)/.20)))[:,:,None]
    normal=normals(support,True)
    phase=8*a+.49*S(3*a+.2)+.82*S(a+sign)+1.36*sign*(1-t)
    # Darts deepen toward the band. Leave the upper cap broad.
    size=(.032*g(t-.665,.185)-.023*g(t-.38,.18)+.008*g(t-.16,.12))*gain
    size+=.010*g(t-.68-.055*C(3*a),.092)
    gather=(.014*C(phase)-.025*g(C(phase*.5),.39)+.009*S(5*a-4*t))*(.35+.95*g(t-.77,.19)) 
    gather+=.010*C(5*a+1.6*t)*g(t-.17,.16)
    support+=normal*size[:,:,None]
    start=support+normal*(gather*gain*.6)[:,:,None]
    finish=normal*(gain*(gather*.78+.008*S(12*a+3*t+sign)*g(t-.79,.14)))[:,:,None]
    finish[:,:,2]+=.009*C(phase)*gain
    gate=ease(t/.18)*ease((1-t)/.16)
 elif k.startswith('tier'):
    j=int(k=='tierB')
    gate=ease(t/.66)
    support=sm(.8,8)
    support+=(p-support)*(.20+.80*(1-gate))[:,:,None]
    normal=normals(support,True)
    wave=(35-5*j)*a+1.04*S(5*a+.48*j)+.53*C(8*a+2*j)+.35*S(12*a+1.2)+1.49*j+.78*t*S(4*a+.13*j)
    q=wave-.36*S(wave)-.14*C(2*wave+.3)
    amp=(.024+.007*C(7*a+1.7*j)+.004*S(3*a))*(.6+.52*t)
    v=amp*(C(q)+.19*S(2*q)-.2*C(2*q))+.006*C(8*a+3*j)
    w=gate*(v+.005*S(2*wave))
    radial=np.stack([S(a),-C(a),np.zeros_like(a)],axis=2)
    start=support+(normal*.56+radial*.44)*(w*.77)[:,:,None]
    finish=(normal*.46+radial*.54)*(w*.93)[:,:,None]
    finish[:,:,2]+=gate*(.013*S(q-.6)+.004*S(2*q)+.011*C(6*a+.15+j*1.3)-.008*j)
    finish[:,:,0]-=.013*gate*S(a)
 else:
    gate=ease(t/.36)
    support=sm(.5,3.5)
    normal=normals(support,True)
    v=(.016*S(11*a+.35*C(4*a)-t)-.008*C(7*a+1.6*t))*gate*(1-.86*ease((C(a)-.4)/.39))
    start=p+normal*(.5*v)[:,:,None]
    finish=normal*(.73*v)[:,:,None];finish[:,:,2]+=.009*S(7*a-.35)*gate
 return support,start,finish,gate
results={};reports={};svgs=[]
for k,f in cfg.items():
 if not (1<=int(f['gores'])<=100 and len(f['grid'])==2 and min(f['grid'])>=4 and np.prod(f['grid'])<=60000 and 0<=f['transfer']<=1):raise ValueError(k)
 p=z[k];closed=k!='bib';shape=f['grid']
 hold,start,sculpt,gate=prepare(k,p)
 X=to_fit(k,sample(start,shape,closed))*M;H=to_fit(k,sample(hold,shape,closed))*M
 seams=np.zeros(shape,bool);seams[0]=True
 if k.startswith('sleeve'):seams[-1]=True
 if k=='bib':seams[:,[0,-1]]=True
 P=paper(H,closed,f['gores'],f['ease'],f['drop'])
 V,R=relax(X,H,P,closed,seams,normals(H,closed),bend=f['bend'],hold=f['hold'],gap=.0028,steps=210)
 dV=sample((V-X)/M,p.shape[:2],closed)
 # Smooth, bounded transfer to the control cage. Keep edge sewing and art direction.
 dV*=np.minimum(1,.036/np.maximum(length(dV),1e-8))[:,:,None]
 dV*=gate[:,:,None]*f['transfer']
 final=start+dV+sculpt
 for name,arr in [('block',p),('cut',start),('delta',dV),('sculpt',sculpt),('final',final),('flat_m',P),('proxy',X/M),('draped',V/M),('anchors',seams)]:
    results[k+'_'+name]=arr.astype('f')
 R.update(adapted=adapt,cut_count=f['gores'],net_top_mm=P[0,:,0].ptp()*1000 if hasattr(P,'ptp') else float(np.ptp(P[0,:,0])*1000),net_hem_mm=float(np.ptp(P[-1,:,0])*1000),hi_max_mm=float(length(dV).max()*M*1000),fine_max_mm=float(length(sculpt).max()*M*1000))
 assert R['pin_max_mm']<.001 and R['hi_max_mm']>.1
 reports[k]=R
 print(k,'raw',round(R['max_move_mm'],3),'transfer',round(R['hi_max_mm'],3),R['trace_step_elastic_J_max_step_mm'][-1],flush=True)
 P=P*1000;xmax=np.ptp(P[:,:,0]);ymax=P[-1,0,1];fct=min(320/xmax,235/ymax)
 def path(q):return ' '.join('%.2f,%.2f'%(180+x*fct,74+y*fct) for x,y in q)
 i=len(svgs)
 svgs.append(f'<g transform="translate({370*(i%3)+16},{370*(i//3)+55})"><rect x="0" y="0" width="356" height="350" fill="#fbf9f5"/><text x="14" y="31" font-size="20">{k}  × {f["gores"]}</text><text x="14" y="54">Top {R["net_top_mm"]:.1f} mm   /   Hem {R["net_hem_mm"]:.1f} mm</text><polygon fill="#eee0ce" stroke="#a86f50" points="{path(np.concatenate((P[:,0],P[::-1,-1])))}"/><polyline stroke="#147e7a" stroke-width="3" points="{path(P[0])}"/><polyline stroke="#728d8b" stroke-dasharray="4 4" points="{path(P[:,P.shape[1]//2])}"/><text x="14" y="336">Length {ymax:.1f} mm</text></g>')
np.savez_compressed(d/'Data/Cloth.npz',**results)
(d/'Data/Solve.json').write_text(json.dumps(reports,indent=1))
(d/'Patterns.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1130 809" font-family="Arial" fill="#193644"><rect width="100%" height="100%" fill="white"/><text x="27" y="34" font-size="20">LINEN   /   Simulation rest panels    ·    schematic, independent scales    ·    net dimensions</text>'+''.join(svgs)+'</svg>',encoding='utf8')
