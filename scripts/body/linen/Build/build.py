"""Rework only the clothing and body on a copy of Linen Studio V14. Inputs are version-specific."""
import sys,json,bpy as b,numpy as np
from pathlib import Path
from mathutils.kdtree import KDTree
from mathutils import Vector
d=Path(__file__).resolve().parent.parent
skill,master,dst=map(Path,sys.argv[sys.argv.index('--')+1:][:3])
sys.dont_write_bytecode=True;sys.path.insert(0,str(skill))
from controls import *
import textile
s=b.context.scene
assert b.app.background and abs(s.unit_settings.scale_length-.23)<1e-5
if dst.exists():raise FileExistsError(dst)
data=np.load(d/'Data/Cloth.npz');cfg=json.loads((d/'Data/Controls.json').read_text(encoding='utf-8-sig'))
mats=json.loads((d/'Data/Fabrics.json').read_text(encoding='utf-8-sig'))
objects=[o for o in s.objects if o.type in ('CURVE','MESH') and o.users_collection[0].name[:2] in {str(i) for i in range(10,21)}]
assert len(objects)==222 and not any(o.data.shape_keys for o in objects)
with b.data.libraries.load(str(master),link=False) as (source,target):
    target.collections=['AT • Body master']
col=target.collections[0];s.collection.children.link(col)
ctrl=next(o for o in col.objects if o.type=='EMPTY')
form=next(o for o in col.objects if o.type=='MESH')
form.hide_render=True;form.hide_set(True)
for name in F:
    init=float(name in F[7:9]);ctrl[name]=init
    ctrl.id_properties_ui(name).update(min=0. if init else -1.,max=1.,default=init,description='布料解算传递和精雕层可归零对照。大幅改体型或裁片后应重新模拟。')
for name,value in cfg.items():
    if name not in B+F or not (0 if name in F[7:9] else -1)<=float(value)<=1:raise ValueError(name)
for name in B+F:
    if name in cfg:ctrl[name]=float(cfg[name])
b.context.view_layer.update()
PANEL={'Apron • fine cotton':'bib','Puff • gathered satin':'sleeveL','Puff • gathered satin.001':'sleeveR','Bell • main skirt':'shell','Petticoat • tier 1':'tierA','Petticoat • tier 2':'tierB'}
# Panel-space finishing masks. Leave the black binding on its original support.
data={k:data[k] for k in data.files}
for name in ('bib','tierA','tierB','shell','sleeveL','sleeveR'):
    block,cut,delta,fine=[data[name+'_'+s] for s in ('block','cut','delta','sculpt')]
    n,m=cut.shape[:2]
    t=np.broadcast_to(np.linspace(0,1,n)[:,None],(n,m))
    x,y,z=block.transpose(2,0,1)
    if name=='shell':
        weight=.61*smooth((.904-t)/.28)
    elif name=='bib':
        weight=.94+0*t
        # Smooth the upper wrap so it clears the waist of the main skirt.
        edge=smooth((.23-t)/.15)
        cut[:,:,1]-=.037*edge
        cut[:,:,0]+=.017*np.sign(x)*edge*smooth(np.abs(x)/.28)
        fine[:,:,1]-=.014*G(t-.685+.94*np.abs(x),.059)*G(t-.31,.24)
    elif name.startswith('tier'):
        j=int(name=='tierB')
        weight=smooth((t-.11)/.62)*.80+.08
        cut[:]=block+(cut-block)*weight[:,:,None]
        cut[:,:,2]-=(.052+.034*j)*(1-smooth((t-.20)/.79))
        cut[:,:,0]-=x*(.031+.005*j)*(1-smooth((t-.25)/.66))
        cut[:,:,1]-=y*(.036+.01*j)*(1-smooth((t-.25)/.66))
        if j:
            # Pull compressed inner seam away from upper thigh, preserve hem arc.
            q=G(abs(x)-.54,.18)*smooth((-y-.14)/.18)*(1-smooth(t/.64))
            cut[:,:,1]-=.097*q
            cut[:,:,0]+=.030*np.sign(x)*G(abs(x)-.662,.116)*G(y+.25,.17)*(1-smooth(t/.52))
    else:
        weight=.66+.16*smooth((t-.64)/.21)
        cut[:,:,0]-=.020*np.sign(x)*G(t-.66,.12)*smooth((np.abs(x)-.71)/.07)
        fine[:,:,0]-=.006*np.sign(x)*G(t-.68,.079)
    if name!='bib' and not name.startswith('tier'):
        cut[:]=block+(cut-block)*(.72 if name=='shell' else .94)
    delta*=weight[:,:,None];fine*=weight[:,:,None]

evidence={};trees={}
def tr(k,points):
    if k not in trees:
        ref=data[k+'_block'].reshape(-1,3);tree=KDTree(len(ref))
        for i,p in enumerate(ref):tree.insert(p,i)
        tree.balance()
        trees[k]=tree,[data[k+'_cut'].reshape(-1,3)-ref,data[k+'_delta'].reshape(-1,3),data[k+'_sculpt'].reshape(-1,3)]
    tree,layers=trees[k]
    Q=[tree.find_n(p,4) for p in points]
    idx=np.array([[n[1] for n in group] for group in Q])
    r=np.array([[n[2] for n in group] for group in Q])
    w=1/(r**2+1e-8);w/=w.sum(1)[:,None]
    return [np.einsum('ijk,ij->ik',arr[idx],w) for arr in layers]
def role(o):
    k=o.users_collection[0].name[:2];n=o.name
    if k=='14':
        if n.startswith('Lining'):return 'skirt'
        return 'tier2' if n.endswith(('2','.001')) else 'tier1'
    return {'10':'torso','11':'torso','12':'torso','13':'skirt','15':'bib','16':'bow','17':'arm','18':'hand','19':'leg','20':'shoe'}[k]
def panels(o,P,r):
    n=o.name
    if n in PANEL:
        k=PANEL[n]
        assert np.max(np.abs(data[k+'_block'].reshape(-1,3)-P))<1e-5
        return [data[k+'_'+name].reshape(-1,3).astype(float) for name in ('cut','delta','sculpt')]
    zero=np.zeros_like(P)
    k=None
    if n.startswith(('Hem •','Gore •')):k='shell'
    if n.startswith(('Apron • side','Apron • hem','Apron • lace','Apron • rolled','Embroidered')):k='bib'
    if n.startswith('Flounce •'):k='tierA' if r=='tier1' else 'tierB'
    if k:
        a,sim,fine=tr(k,P)
        return P+a,sim,fine
    return P.copy(),zero.copy(),zero.copy()
def detail(o,r,P):
    x,y,z=P.T;a=abs(x);side=np.sign(x);v=np.zeros_like(P);X,Y,Z=v.T;n=o.name
    if r=='leg' and n.startswith('Stocking • sculpted'):
        u=(a-np.interp(z,[.5,1.8,2.53,3.3,4.2],[.36,.394,.303,.337,.34]))/np.interp(z,[.6,1.8,2.55,3.6],[.11,.21,.2,.34])
        front=smooth((-.045-y)/.19)
        X+=side*(u*(.014*G(z-1.86-.137*u,.29)-.013*G(z-2.29,.133)-.008*G(z-1.05,.22)))
        X+=side*.01*G(z-2.68,.185)*G(u-.56,.41)
        Y-=front*(.009*G(z-2.55,.119)*G(u,.65)-.006*G(z-2.425,.058)*G(u,.74)+.008*G(z-1.88,.43)*G(u-.22,.27))
        Y+=smooth((y+.055)/.13)*(.014*G(z-1.97-.125*u,.33)-.015*G(z-2.49,.065))
    if r=='bow':
        q=(z-4.814)+.052*smooth(a/.4)
        Y+=.026*(G(q-.049,.034)-.77*G(q+.003,.026)-.51*G(q+.081,.038))*G(a-.163,.168)*smooth((a-.025)/.09)
        Y+=.022*G(z-4.25,.28)*np.sin(16*a+3*z)
        Z+=.024*G(a-.23,.17)*G(z-4.924,.05)
    if n.startswith('Elbow • bias'):
        ang=np.arctan2((a-.77)-(.51*(5.05-z)),.05-y)
        q=.009*np.cos(19*z+1.7*np.sin(ang)+.48*side)*G(z-5.11,.258)
        X+=side*q*np.sin(ang);Y-=q*np.cos(ang)
    if r=='bib' and n.startswith(('Apron • hem','Apron • lace','Apron • side g','Apron • side lace')):
        Z+=.008*np.sin(35*x+4*z)*G(z-3.86,.086);Y+=.006*np.cos(33*x)*G(z-3.86,.118)
    if n.startswith(('Apron bow • ribbon','Ribbon • turned','Ribbon • bias')):
        Y-=.036*G(z-4.055,.23)
        Y+=.027*G(z-4.675,.132)
    if n.startswith('Lining •'):
        X-=.014*x;Y-=.017*y
    return v
contour=json.loads((d/'Data/Contour.json').read_text())
def residual(D,r):
    # Precalibrated neutral-to-art offsets. Use the fitted preset as a fixed reference, never chase the sliders.
    loc=D.copy()
    for key,val in offsets(D,r):
        if key in reference:loc+=val*reference[key]
    x,y,z=loc.T
    row=841-100*z
    def diff(k,margin):
        h=contour[k];a=np.array(h['values'])
        u=row-h['first'];last=len(a)-1
        return np.interp(u,np.arange(len(a)),a)*smooth((u+margin)/margin)*smooth((last+margin-u)/margin)
    v=np.zeros_like(loc);X,Y,Z=v.T
    if r in ('torso','bib','skirt','bow','tier1','tier2'):
        X+=.005*diff('waist',10)*np.clip(x/.34,-1.,1.)
    if r=='arm':
        X+=.005*diff('puff',11)*np.sign(x)*smooth((abs(x)-.485)/.183)
    if r=='leg':
        X+=.005*diff('legs',18)*np.sign(x)*smooth((abs(x)-.20)/.22)
        center=np.interp(z,[.7,1.35,1.85,2.5,3.3],[.046,.12,.122,-.075,-.021])
        Y+=(y-center)*diff('depth',19)
    return v
reference=json.loads((d/'Data/Target.json').read_text(encoding='utf-8-sig'))
for o in objects:
    if o.data.users>1:o.data=o.data.copy()
    r=role(o);P=coordinates(o)
    base,sim,fine=panels(o,P,r)
    fine+=detail(o,r,P)
    if r!='hand' and r!='shoe':base=base+residual(base+sim+fine,r)
    # Keep the front apron under its satin band. Roll selvedges with the same local offset.
    if o.name.startswith(('Waist ribbon • satin','Sash selvedge')):
        x,y,z=base.copy().T
        f=smooth((-y-.09)/.24);q=smooth((abs(x)-.056)/.30)
        base[:,0]+=np.sign(x)*(.028+.036*f)*smooth(abs(x)/.34)
        base[:,1]-=(.024+.046*q)*f-.015*smooth((y-.01)/.27)
    if '--fast' in sys.argv:
        D=base+sim+fine
        a=D.copy()
        for key,q in offsets(D,r):
            if key in cfg:a+=q*cfg[key]
        write(o,a)
    else:apply(o,ctrl,r,base,sim,fine)
    evidence[o.name]=dict(role=r,n=len(base),simulation=float(np.max(abs(sim))),fine=float(np.max(abs(fine))))
print('Updated objects',len(objects),flush=True)
history={}
for name,params in mats.items():
    m=b.data.materials['Fabric / '+name]
    history[name]=textile.tune(m,*params)
# Keep the packed studio and all reference assets local.
for im in b.data.images:
    if im.source=='FILE' and not im.packed_file and im.users and im.has_data:im.pack()
b.ops.object.select_all(action='DESELECT');ctrl.select_set(True);b.context.view_layer.objects.active=ctrl
b.context.view_layer.update()
s['AT_study']='V15 | tailored study';s['AT_saved']=json.dumps({k:ctrl[k] for k in B+F},ensure_ascii=False)
for area in b.context.screen.areas:
    if area.type=='PROPERTIES':area.spaces.active.context='OBJECT'
t=b.data.texts.new('AT | 身体与衣装')
t.write('控制器 AT | Body & Cloth 的自定义属性 B01–22 调体型，F01–10 调服装。F08 和 F09 分别是布料求解传递和雕刻权重，关掉可分层检查。数据块 AT | Form 是隐藏的制衣人台，工程采用原版颈、手、袜和鞋等可见身体部件。使用 Build/restore.py 可恢复交付值。大幅改体型后需重新检查衣片和装饰。')
dst.with_suffix('.json').write_text(json.dumps(dict(objects=evidence,materials=history),ensure_ascii=False,indent=1),encoding='utf8')
b.context.preferences.filepaths.save_version=0;b.ops.wm.save_as_mainfile(filepath=str(dst),compress=True)
