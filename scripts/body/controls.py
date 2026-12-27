"""Blender: shared, additive body shape controls in a canonical 0.23 m per unit dress-form space.
Z up, front looking toward -Y, ankle height .65; neutral origin at floor. Single-user local meshes and POLY paths.
"""
import numpy as np
try:
    import bpy as b
except ModuleNotFoundError:
    b=None  # offsets() also runs outside Blender in the panel solver
BODY=['肩宽','肩斜','胸廓宽','胸廓深','腰宽','腰深','胯宽','胯深','腰线高度','膝位高度','大腿宽','大腿深','小腿宽','小腿深','踝围','上臂围','腕围','手臂外展','手长','鞋长','膝距','腿肚高度']
CLOTH=['主裙张角','前后裙深','裙摆长度','围裙展宽','袖山蓬量','蝴蝶结翼宽','白边层差','模拟传递','精雕细褶','袖口开度']
def ids(names,tag):return [tag+str(i+1).zfill(2)+' '+name for i,name in enumerate(names)]
B=ids(BODY,'B');F=ids(CLOTH,'F')
def empty(col,keys):
    o=b.data.objects.new('AT | Body & Cloth',None);col.objects.link(o)
    o.empty_display_size=.145;o.location=(0,0,0);o.show_in_front=True
    for name in keys:
        init=float(name in F[7:9])
        o[name]=init
        o.id_properties_ui(name).update(min=0. if init else -1.,max=1.,default=init,description='叠加权重。调整前记录原值，极值组合需检查穿插。')
    return o
def G(x,r):return np.exp(-(x/r)**2)
def smooth(x):
    x=x.clip(0,1);return x*x*(3-2*x)
def coordinates(o):
    if o.type=='MESH':
        X=np.empty((len(o.data.vertices),3),'f');o.data.vertices.foreach_get('co',X.ravel())
    elif o.type=='CURVE' and all(len(s.bezier_points)==0 for s in o.data.splines):
        X=np.array([v.co[:3] for s in o.data.splines for v in s.points])
    else:raise ValueError('Unsupported '+o.name)
    T=np.array(o.matrix_world)
    return X@T[:3,:3].T+T[:3,3]
def local(o,P):
    T=np.array(o.matrix_world.inverted());return np.ascontiguousarray(P@T[:3,:3].T+T[:3,3],dtype='f')
def write(o,X):
    a=local(o,X)
    if o.type=='MESH':
        o.data.vertices.foreach_set('co',a.ravel());o.data.update()
    else:
        for p,v in zip((v for s in o.data.splines for v in s.points),a):p.co=(*v,p.co.w)
def bind(o,ctrl,key,X):
    if not o.data.shape_keys:o.shape_key_add(name='Basis',from_mix=False)
    sk=o.shape_key_add(name=key,from_mix=False);sk.slider_min=0 if key in F[7:9] else -1
    V=local(o,X)
    if len(V)!=len(sk.data):raise ValueError(o.name)
    if o.type=='MESH':sk.data.foreach_set('co',V.ravel())
    else:
        for v,co in zip(sk.data,V):v.co=co
    driver=sk.driver_add('value').driver;driver.type='AVERAGE'
    var=driver.variables.new();var.name='weight';var.type='SINGLE_PROP';var.targets[0].id=ctrl
    var.targets[0].data_path='["'+key+'"]'
def offsets(P,role):
    x,y,z=P.T;a=np.abs(x);s=np.sign(x);man=role=='form';arms=role in ('arm','hand')
    if man:
        arm=smooth((a-.41-.175*np.clip(5.78-z,0,2))/.19)*smooth((z-3.4)/.12)
        leg=smooth((4.32-z)/.52)*(1-arm)
    else:arm=float(arms);leg=float(role in ('leg','shoe'))
    torso=1-arm-leg
    ext=arm+smooth((a-.24)/.30)*torso
    gate=smooth((6.27-z)/.29)
    def v(dx=0,dy=0,dz=0):
        return np.column_stack(np.broadcast_arrays(dx,dy,dz,z)[:3])
    sh=smooth((z-4.25)/1.53)*gate*ext
    yield B[0],v(.082*s*sh)
    yield B[1],v(0,0,-.067*sh*G(z-5.97,.49))
    for j,h,width,amount in [(2,5.57,.37,.105),(4,4.995,.245,.135),(6,4.29,.53,.085)]:
        w=G(z-h,width)*(1-arm)*gate*amount
        yield B[j],v(x*w)
        yield B[j+1],v(0,(y+.047)*w)
    # Torso compresses above the sash. Feet and collar stay put.
    yield B[8],v(0,0,.133*smooth((z-.71)/3.83)*smooth((6.08-z)/.97)*(1-arm))
    yield B[9],v(0,0,.137*leg*smooth((z-.64)/1.64)*smooth((4.23-z)/1.34))
    cx=np.interp(z,[0,.63,1.35,1.92,2.54,3.13,3.72,4.27],[.356,.36,.383,.396,.303,.331,.359,.34])
    cy=np.interp(z,[0,.61,1.46,1.85,2.52,3.24,4.26],[-.22,.038,.119,.125,-.081,-.024,.02])
    for j,h,width in [(10,3.4,.56),(12,1.795,.525)]:
        mask=leg*G(z-h,width)*.135
        yield B[j],v((x-s*cx)*mask)
        yield B[j+1],v(0,(y-cy)*mask)
    ank=leg*G(z-.794,.211)*.12
    yield B[14],v((x-s*cx)*ank,(y-cy)*ank)
    ax=np.interp(z,[3.50,4.13,4.72,5.1,5.54,6.05],[1.41,1.19,.92,.755,.636,.52])
    for j,h,width in [(15,5.62,.397),(16,4.26,.227)]:
        w=arm*G(z-h,width)*.119
        yield B[j],v((x-s*ax)*w,(y-.02)*w)
    yield B[17],v(arm*.128*s*smooth((5.96-z)/2.46))
    yield B[18],v(arm*.027*s*smooth((4.13-z)/.59),0,-arm*.058*smooth((4.13-z)/.59))
    yield B[19],v(0,-.072*leg*smooth((-y-.02)/.56)*smooth((.63-z)/.25))
    yield B[20],v(s*.054*leg*G(z-2.50,.63))
    yield B[21],v(0,0,.124*leg*G(z-1.86,.48))
    if role in ('skirt','tier1','tier2','bib','bow'):
        low=smooth((4.85-z)/.97)
        yield F[0],v(x*.077*low)
        yield F[1],v(0,y*.081*low)
        yield F[2],v(0,0,-.11*low)
        if role=='bib':yield F[3],v(.084*x*low)
        if role=='bow':yield F[5],v(.185*x)
        if role.startswith('tier'):
            yield F[6],v(0,0,(-.048 if role=='tier2' else .016)*smooth((4.13-z)/.42))
    if role=='arm':
        w=.17*G(z-5.705,.177)
        yield F[4],v((x-s*ax)*w,(y-.01)*w,.018*G(z-5.94,.104))
        w=.14*G(z-4.635,.13)
        yield F[9],v((x-s*ax)*w,(y-.02)*w)
def apply(o,ctrl,role,base,sim=0,fine=0):
    if o.data.users!=1 or o.data.shape_keys:raise ValueError('Use a clean single-user mesh '+o.name)
    write(o,base)
    D=base+sim+fine
    for key,off in offsets(D,role):
        if np.max(np.abs(off))>.000035:bind(o,ctrl,key,base+off)
    for k,q in zip(F[7:9],(sim,fine)):
        if np.max(np.abs(q))>1e-7:bind(o,ctrl,k,base+q)
    o['AT_role']=role
