"""Compare every master against the unmodified mesh and measure neutral shapes in scene mm."""
import bpy as b
import sys,json,hashlib
import numpy as np
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent))
from bridge import coords, pose, data
root=Path(__file__).resolve().parents[2]/'assets/head'
def open_scene(path):
    b.ops.wm.open_mainfile(filepath=str(path.resolve()),use_scripts=False,load_ui=False)
    s=b.context.scene;h=next(o for o in s.objects if o.name.startswith('Head •'))
    return s,h
def faces(mesh):
    a=np.empty((len(mesh.loop_triangles),3),dtype='i');mesh.loop_triangles.foreach_get('vertices',a.ravel())
    return a
def normal(p):
    v=p[F]
    return np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
def flips(N,P):
    T=normal(P)
    return int(((T*N).sum(1)<=0).sum())
def metrics(s,h):
    def pts(o):return coords(o.data.vertices).astype(float)*s.unit_settings.scale_length*1000
    p=pts(h)
    x,y,z=p.T
    upper,lower=[pts(s.objects[n+'.L']) for n in ('Upper','Lower')]
    def mid(a):
        i=np.argmin(abs(a[:,0]-a[:,0].mean()))
        return np.mean(a[abs(a[:,0]-a[:,0].mean())<.55],axis=0)
    inner,outer=[upper[abs(upper[:,0]-u)<.35].mean(axis=0) for u in (upper[:,0].min(),upper[:,0].max())]
    pupil=pts(s.objects['Pupil.L']).mean(axis=0)
    eyeZ=pupil[2]; chin=z.min()
    line=eyeZ-chin
    def width(t):
        plane=chin+line*t
        a,b,c=p[F].transpose(1,0,2)
        def edges(a,b):
            idx=(a[:,2]>plane)!=(b[:,2]>plane)
            return a[idx,0]+(b[idx,0]-a[idx,0])*(plane-a[idx,2])/(b[idx,2]-a[idx,2])
        u=np.concatenate([edges(a,b),edges(b,c),edges(c,a)])
        return float(u.max()-u.min())
    return {k:round(float(v),4) for k,v in dict(cranium_width=np.ptp(x),height=np.ptp(z),eye_chin=line,cheek=width(.73),jaw=width(.33),chin=width(.12),pupil_distance=2*pupil[0],eye_width=outer[0]-inner[0],lid_center=mid(upper)[2]-mid(lower)[2],canthus_height=outer[2]-inner[2],nose_front=-y.min()).items()}
def fingerprints(s):
    b.context.view_layer.update();dg=b.context.evaluated_depsgraph_get()
    return {o.name:hashlib.sha256(coords(o.evaluated_get(dg).data.vertices).tobytes()).hexdigest() for o in s.objects if o.type=='MESH'}
def check(path):
    s,h=open_scene(path);ctrl,names=data(s,h)
    p=coords(h.data.vertices)
    assert np.array_equal(F,faces(h.data))
    assert all(ctrl[n]==0 for n in names.values())
    if list(b.utils.blend_paths(absolute=True,packed=False)):raise ValueError('external resources')
    m=metrics(s,h);g=normal(p)
    rec=dict(id=path.stem,controls=len(names),measurement_mm=m,mesh_hash=hashlib.sha256(p.tobytes()).hexdigest(),rest_over90=flips(origN,p),test_over90={},base_vertices=len(p))
    combo={'openness':.34,'blink':.44,'lookX':.62,'lookZ':.34,'brow':.37,'angle':-.24,'wide':.31}
    alt={'jaw':-.48,'taper':-.35,'length':-.55,'projection':.24,'angle':-.4,'iris':.57,'lookX':-.52,'brow':.43,'smile':.53,'browArch':.35,'openness':.48,'midface':-.42,'zygoma':-.42}
    start=fingerprints(s)
    for label,v in [('expression',combo),('adjust',alt),('close',{'blink':1}),('half',{'blink':.5}),('slit',{'openness':-.8}),('wide',{'openness':.8}),('squint',{'blink':.8,'openness':-.65}),('low',{'midface':-.9,'zygoma':.65})]:
        pose(s,h,{k:a for k,a in v.items() if k in names})
        evaluated=coords(h.evaluated_get(b.context.evaluated_depsgraph_get()).data.vertices)
        rec['test_over90'][label]=flips(g,evaluated)
        if label=='expression':changed=fingerprints(s)
    pose(s,h,{});reset=fingerprints(s)
    rec['reset_diff']=[k for k in start if start[k]!=reset[k]]
    rec['expression_active']=sum(start[k]!=changed[k] for k in start)
    rec['meshes']=len(start)
    assert not rec['reset_diff'] and rec['expression_active']>0
    print('CHECK',path.stem,rec['rest_over90'],rec['test_over90'],rec['measurement_mm'],flush=True)
    return rec
folder,report=map(Path,sys.argv[sys.argv.index('--')+1:][:2])
if report.exists():raise FileExistsError(report)
s,h=open_scene(root/'HeadMaster.blend')
F=faces(h.data);origN=normal(coords(h.data.vertices))
records=[check(r) for r in [root/'HeadMaster.blend',*sorted(folder.glob('*.blend'))]]
assert len(set(r['mesh_hash'] for r in records))==len(records)
with report.open('x',encoding='utf8') as f:json.dump(records,f,ensure_ascii=False,indent=1)
