"""Blender 5.3. Fit the reusable head controls to the calibrated Linen V9 topology once."""
import sys, json
from pathlib import Path
import bpy as b
import numpy as np
from mathutils.bvhtree import BVHTree
sys.dont_write_bytecode=True
from math import pi
from collections import Counter
args=sys.argv[sys.argv.index('--')+1:]
source,base,full=map(Path,args[:3])
if base.exists() or full.exists() or base.resolve()==full.resolve():raise FileExistsError('Use two new files')
b.ops.wm.open_mainfile(filepath=str(source.resolve()),use_scripts=False,load_ui=False)
S=b.context.scene
S.render.use_persistent_data=False
H=next(o for o in S.objects if o.name.startswith('Head •'))
assert len(H.data.vertices)==307936 and abs(S.unit_settings.scale_length-.04)<1.e-6
face=next(c for c in S.collection.children if c.name.startswith('01 '))
eyes=next(c for c in S.collection.children if c.name.startswith('02 '))
parts=list(face.all_objects)+list(eyes.all_objects)
assert len(parts)==59 and not any(o.data.shape_keys for o in parts)
C=b.data.objects.new('00_HEAD • 头部参数',None);S.collection.objects.link(C)
C.empty_display_type='CIRCLE';C.empty_display_size=.6; C.location=(0,0,-3.25)
C.show_in_front=True
controls=[
('jaw','下颌宽','正值拓宽下颌后段'),('taper','下巴宽','正值减弱下巴收尖'),('length','颏尖高度','正值向下延长'),('projection','下巴前伸','保留嘴部'),('cheek','脸颊饱满','眼下至下颌的曲面'),('nose','鼻尖前伸','仅调鼻尖，鼻根和鼻孔位置不动'),
('mouth','嘴宽','控制嘴角外展'),('smile','嘴角上扬','轻微闭唇表情'),
('spacing','眼距','联动眼窝与眼部各层'),('angle','眼尾上挑','围绕眼中部调整'),('wide','眼宽','两侧眼角相向或分开'),
('brow','眉高','正值抬眉'),('slope','眉尾倾角','正值抬高外侧眉尾'),
('iris','虹膜大小','虹膜、瞳孔与反光同比调整'),('pupil','瞳孔大小','瞳孔局部调整'),('lookX','视线水平','正值向画面右'),('lookZ','视线垂直','正值抬眼'),
('blink','闭眼','0 睁开，1 闭合。与视线组合时检查遮挡')]
names={}
for i,(k,label,desc) in enumerate(controls,1):
    names[k]=n=f'{i:02} {label}'
    C[n]=0.;C.id_properties_ui(n).update(min=0. if k=='blink' else -1.,max=1.,default=0.,description=desc,precision=3)
S['head_params']=json.dumps(names,ensure_ascii=False)
S['head_version']='AHP / Linen V9 / 1'
S['head_control']=C.name
C['source_id']='Linen V9'
C.hide_render=True
def link(kb,k,expr=None,second=None):
    drv=kb.driver_add('value').driver
    drv.type='SCRIPTED' if expr else 'AVERAGE'
    for var,code in [('a',k),('b',second)]:
        if not code: continue
        v=drv.variables.new(); v.name=var; v.type='SINGLE_PROP'
        v.targets[0].id=C;v.targets[0].data_path='["'+names[code]+'"]'
    if expr: drv.expression=expr
def get(o):
    p=np.empty((len(o.data.vertices),3),'f');o.data.vertices.foreach_get('co',p.ravel())
    return p.astype(float)
def key(o,k,p,expr=None,sub='',second=None):
    if not o.data.shape_keys:o.shape_key_add(name='Basis',from_mix=False)
    kb=o.shape_key_add(name=names[k]+sub,from_mix=False)
    kb.slider_min=0 if k=='blink' else -1;kb.slider_max=1
    assert np.isfinite(p).all()
    kb.data.foreach_set('co',np.ascontiguousarray(p,dtype='f').ravel())
    link(kb,k,expr,second)
def ss(a):
    t=np.clip(a,0.,1.);return t*t*(3-2*t)
def ga(a,r):return np.exp(-(a/r)**2)
def globe(x,h):
    a=x-86;z=h-438+.17*a
    return -208.95+.408*a+.00524*a*a+.000015*a**3+.0084*z*z
def border(x):
    A=np.array([[0,446.6,446.6],[.075,440.5,448.5],[.20,433.8,452.35],[.34,428.7,455.2],[.49,425.45,455.4],[.61,423.95,453.9],[.745,422.4,449.52],[.862,421.7,440.55],[.95,420.9,428.2],[1,420.,420.]])
    t=np.clip((x-41.5)/100,0,1)
    i=np.clip(np.searchsorted(A[:,0],t)-1,0,len(A)-2)
    p,q,r,s=[A[np.clip(i+d,0,len(A)-1)] for d in [-1,0,1,2]]
    a=r[:,0]-q[:,0];u=(t-q[:,0])/a
    return [q[:,j]+(r[:,j]-q[:,j])*u**2*(3-2*u)+a*u*(1-u)*((1-u)*(r[:,j]-p[:,j])/(r[:,0]-p[:,0])-u*(s[:,j]-q[:,j])/(s[:,0]-q[:,0]))for j in (1,2)]
def aperture(h):
    # Trace the two inner open loops by connectivity, never by vertex order.
    m=h.data
    L=np.empty(len(m.loops),'i');m.loops.foreach_get('edge_index',L)
    E=np.empty((len(m.edges),2),'i');m.edges.foreach_get('vertices',E.ravel())
    U=E[np.bincount(L,minlength=len(E))==1]
    ids=np.unique(U)
    co=get(h)
    ids=ids[(co[ids,1]<-1)&(co[ids,2]<-.35)&(co[ids,2]>-1.2)]
    assert len(ids)==832,('unexpected apertures',len(ids))
    layers=[ids];seen=np.zeros(len(co),bool);seen[ids]=True
    for i in range(45):
        crossed=seen[E[:,0]]^seen[E[:,1]]
        ring=np.unique(E[crossed]);ring=ring[~seen[ring]]
        assert len(ring)==832,(i,len(ring))
        # Reorder by matching radial edges.
        M=E[crossed];D={int(a if seen[a] else b):int(b if seen[a] else a) for a,b in M}
        layers.append(np.array([D[n] for n in layers[-1]]));seen[ring]=True
    return np.stack(layers)
rings=aperture(H)
def pack(p,dx=0,dy=0,dh=0):
    z=p.copy();z[:,0]+=dx*.01;z[:,1]+=dy*.01;z[:,2]-=dh*.01;return z
def preserve_margin(mesh,p,target):
    # Project just the excessively rotated faces back towards their original oriented area.
    # Use all contact vertices for the correction. Interior folds are not removed by shading.
    faces=np.empty((len(mesh.loop_triangles),3),'i')
    mesh.loop_triangles.foreach_get('vertices',faces.ravel())
    partial=faces[(np.abs(target-p).sum(1)[faces]>1.e-10).any(1)]
    src=p[partial];normal=np.cross(src[:,1]-src[:,0],src[:,2]-src[:,0])
    weights=np.linalg.norm(normal,axis=1)
    normal/=np.maximum(weights,1.e-15)[:,None]
    # Most triangles are well conditioned and do not need correction.
    test=target[partial]
    val=(np.cross(test[:,1]-test[:,0],test[:,2]-test[:,0])*normal).sum(1)
    low=partial[val<weights*.06]
    if not len(low):return target
    roi=np.isin(partial,np.unique(low)).any(1)
    for _ in range(3):roi=np.isin(partial,np.unique(partial[roi])).any(1)
    f=partial[roi];n=normal[roi];w=weights[roi]
    for _ in range(768):
        t=target[f];e=t[:,1]-t[:,0];v=t[:,2]-t[:,0]
        bad=.085*w-(np.cross(e,v)*n).sum(1)
        idx=bad>0
        if not idx.any():break
        g1=np.cross(v[idx],n[idx]);g2=np.cross(n[idx],e[idx])
        G=np.stack([-g1-g2,g1,g2],1)
        corr=(bad[idx]*.55/np.maximum((G*G).sum((1,2)),1e-16))[:,None,None]*G
        np.add.at(target,f[idx],corr)
    return target
def field(o):
    p=get(o);x,y,h=p[:,0]*100,p[:,1]*100,362-100*p[:,2]
    u=abs(x);sg=np.sign(x);front=ss((-y-94)/55)
    if o==H:
        g=ss((h-484)/48)*ss((630-h)/60)*ss((-y+2)/64)
        key(o,'jaw',pack(p,dx=x*.102*g*ss((u-34)/61)))
        key(o,'taper',pack(p,dx=sg*7.8*ga(u-45,44)*ga(h-604,35)*ss(u/43)*front))
        key(o,'length',pack(p,dh=12.0*ss((h-575)/55)))
        key(o,'projection',pack(p,dy=-8.5*ss((h-573)/37)*ga(u,64)*ss((-y-55)/108)))
        key(o,'cheek',pack(p,dy=-6*ga(u-96,49)*ga(h-501,34)*front*ss((h-456)/28)))
        key(o,'nose',pack(p,dy=-5*ga(u,20)*ga(h-506,16)*ss((-y-247)/17)))
    if o==H or o.name.startswith('Cupid '):
        g=ss((h-534)/19)*ss((590-h)/20)*ss((86-u)/43)*front
        key(o,'mouth',pack(p,dx=.145*x*g))
        key(o,'smile',pack(p,dh=-4.6*g*ss((u-5)/23)))
    if o!=H and o.name not in eyes.all_objects:return
    w=ss((u-8)/31)*ss((178-u)/32)*ss((h-329)/37)*ss((495-h)/36)*ss((-y-95)/52) if o==H else 1
    if o==H:w[rings[:10].ravel()]=1
    key(o,'spacing',pack(p,dx=sg*6*w))
    key(o,'angle',pack(p,dh=-(u-86)*.092*w))
    key(o,'wide',pack(p,dx=sg*(u-88)*.082*w))
    if o==H:
        # A continuous screen-height field avoids folding triangles on rays near both canthi.
        t,b=border(u)
        edge=np.clip(h,t,b)
        fall=ss(1-np.abs(h-edge)/42)*ss((-y-85)/65)
        xp=np.linspace(20,160,1401);top,bot=border(xp)
        kernel=ga(np.arange(-90,91),32.)
        center=np.interp(u,xp,np.convolve(top+.735*(bot-top),kernel/kernel.sum(),mode='same'))
        dh=(center-edge)*fall*.97*ss((u-29)/10)*ss((155-u)/10)
        dy=(globe(u,h+dh)-globe(u,h))*.82-ss((b-t)/19)*fall*.85
        key(o,'blink',preserve_margin(o.data,p,pack(p,dy=dy,dh=dh)))
        return
    nm=o.name.rsplit('.',1)[0]
    if nm=='Brow':
        key(o,'brow',pack(p,dh=-6.0))
        key(o,'slope',pack(p,dh=-(u-80)*.105))
    if nm in ['Upper','Lower','Crease']:
        t,b=border(u);top=nm!='Lower';c=t+.735*(b-t)
        q=c-(t if top else b)
        if nm=='Crease':q*=.65
        dy=globe(u,h+q)-globe(u,h)-(1.15 if top else .42)*ss((b-t)/12)
        key(o,'blink',pack(p,dh=q,dy=dy))
    if nm in ('Jade iris','Pupil','Caustic') or nm.startswith('Catchlight'):
        def optical(k,du,dh):
            key(o,k,pack(p,dx=du*sg,dy=globe(u+du,h+dh)-globe(u,h),dh=dh))
        optical('lookX',6*sg,0)
        optical('lookZ',0,-4.2)
        optical('iris',.115*(u-85.8),.115*(h-434.7))
        if nm=='Pupil':optical('pupil',.18*(u-85.8),.18*(h-434.5))
    if nm in ('Sclera','Jade iris','Pupil','Caustic') or nm.startswith('Catchlight'):
        key(o,'blink',pack(p,dy=6.4),'max(0,(a-0.78)/0.22)')
field(H)
for o in [o for o in parts if o!=H and (o.name.startswith('Cupid ') or o.name in eyes.all_objects)]:
    field(o)
# Match each lash root only on its designated band. The rest offset is carried by the root.
anchors=[]
for side in ('L','R'):
    for stem in ['Upper','Lower']:
        o=S.objects[stem+'.'+side];v=get(o);m=o.data
        F=np.empty((len(m.loop_triangles),3),'i');m.loop_triangles.foreach_get('vertices',F.ravel())
        tree=BVHTree.FromPolygons(v.tolist(),F.tolist(),all_triangles=True)
        k=o.data.shape_keys.key_blocks[names['blink']]
        e=np.empty_like(v,dtype='f'); k.data.foreach_get('co',e.ravel()); delta=e-v
        for nm in (['Wing','Silk 01','Silk 02','Silk 03'] if stem=='Upper' else ['Lash %02d'%i for i in range(7)]):
            ob=S.objects[nm+'.'+side];p=get(ob);q=p.copy()
            for j in range(7):
                n=j*35
                pt,normal,idx,dist=tree.find_nearest(p[n]);tri=F[idx]
                weight=np.linalg.lstsq(np.vstack([v[tri].T,np.ones(3)]),np.r_[np.array(pt),1.],rcond=None)[0]
                q[n:n+35]+=weight@delta[tri]
                anchors.append([ob.name,n,o.name,tri.tolist(),weight.tolist(),(p[n]-weight@v[tri]).tolist()])
            key(ob,'blink',q)
S['attachment_map']=json.dumps(anchors)
for ob in list(b.context.selected_objects):ob.select_set(False)
C.select_set(True);b.context.view_layer.objects.active=C
b.context.view_layer.update()
for area in b.context.screen.areas:
    if area.type=='PROPERTIES':area.spaces.active.context='OBJECT'
    if area.type=='VIEW_3D':
        sp=area.spaces.active
        sp.region_3d.view_perspective='CAMERA';sp.region_3d.view_camera_zoom=10
        sp.overlay.show_overlays=False;sp.shading.type='SOLID';sp.shading.color_type='MATERIAL'
T=b.data.texts.new('使用说明 • Head')
T.write('选中 00_HEAD，在对象属性的自定义属性中拖动 01–18。归零恢复原始头部。\n18 从 0 拉至 1 检查闭眼。眼白和瞳片由眼睑遮盖。组合参数先以中间值检查。\n当前母版沿用 Linen V9 的静态面部和眼部，发型独立。没有开口说话、身体骨骼或引擎绑定。')
b.context.preferences.filepaths.save_version=0
def save(path):
    b.ops.wm.save_as_mainfile(filepath=str(path.resolve()),compress=True,relative_remap=False)
save(full)
# In-memory copy only. Drop hairstyle and ornaments, keeping ear, neck, camera and lighting.
for c in list(S.collection.children):
    if not c.name.startswith(('01 ','02 ','09 ')):
        S.collection.children.unlink(c)
b.data.orphans_purge(do_recursive=True)
S['notes']='Head master • authoring copy from existing Linen V9'
b.context.view_layer.update()
save(base)
print('HEAD_MASTER',len(anchors),len(names),len(S.objects),flush=True)
