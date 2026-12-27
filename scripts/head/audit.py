"""Validate controller dependency, base restoration and root offsets without saving."""
import bpy as b,numpy as np,sys,json,hashlib
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent))
from bridge import pose,coords,topo,data
args=sys.argv[sys.argv.index('--')+1:]
src,out=map(Path,args[:2])
if out.exists():raise FileExistsError(out)
if len(args)>2:
    b.ops.wm.open_mainfile(filepath=str(Path(args[2]).resolve()),use_scripts=False,load_ui=False)
    original={o.name:topo(o.data) for o in b.context.scene.objects if o.type=='MESH'}
else:original={}
b.ops.wm.open_mainfile(filepath=str(src.resolve()),use_scripts=False,load_ui=False)
s=b.context.scene;h=next(o for o in s.objects if o.name.startswith('Head •'))
c,names=data(s,h)
initial={k:c[n] for k,n in names.items()}
active={o.name:o for o in s.objects if o.type=='MESH' and o.data.shape_keys}
snap={o.name:coords(o.data.vertices) for o in active.values()}
mismatch=[o.name for o in s.objects if o.type=='MESH' and original and original.get(o.name)!=topo(o.data)]
if original and len(s.objects)>100:
    assert set(original)=={o.name for o in s.objects if o.type=='MESH'}
assert not mismatch,mismatch
# Evaluate the control surface, independent of solidify's shell generation or reindexing.
for ob in active.values():
    for mod in ob.modifiers:mod.show_viewport=False
b.context.view_layer.update()
dg=b.context.evaluated_depsgraph_get()
def ev(n):
    o=active[n].evaluated_get(dg); v=coords(o.data.vertices)
    if not np.isfinite(v).all():raise ValueError(n)
    return v[:len(snap[n])]
def check():
    return max(float(np.abs(ev(n)-P).max()) for n,P in snap.items())
pose(s,h,{})
zero=check()
anchors=json.loads(s['attachment_map'])
mm=s.unit_settings.scale_length*1000
info={'base':zero,'initial':initial,'controls':{},'parts':len(active),'root_count':len(anchors),'source_meshes':len(original),'mesh_mismatch':mismatch,'profiles':{}}
for k,nm in names.items():
    pose(s,h,{k:.8})
    linked=[name for name,o in active.items() if nm in o.data.shape_keys.key_blocks]
    peaks=[float(np.linalg.norm(ev(name)-snap[name],axis=1).max()*mm) for name in linked]
    assert peaks and max(peaks)>.01,(k,peaks)
    info['controls'][k]=dict(name=nm,objects=len(linked),max_mm=max(peaks))
F=np.empty((len(h.data.loop_triangles),3),'i');h.data.loop_triangles.foreach_get('vertices',F.ravel())
def areas(p):
    a,b,c=p[F].transpose(1,0,2)
    return np.cross(b-a,c-a)
N=areas(snap[h.name])
for label,values in [('half',{'blink':.5}),('closed',{'blink':1}),('look',{'lookX':1,'lookZ':.6}),('combo',{'wide':.33,'angle':-.4,'spacing':.35,'blink':.6,'lookX':-.4}),('jaw',{'jaw':-.48,'taper':.61,'projection':-.54,'length':.54,'cheek':-.52})]:
    pose(s,h,values); M={n:ev(n) for n in active}
    err=[];stale=[]
    for ob,i,band,tri,w,offset in anchors:
        q=np.array(w)@M[band][tri]+np.array(offset)
        err.append(np.linalg.norm(q-M[ob][i])*mm);stale.append(np.linalg.norm(q-snap[ob][i])*mm)
    m=areas(M[h.name]);flip=((N*m).sum(1)<0)
    info['profiles'][label]=dict(root_offset_residual_mm=float(max(err)),if_static_max_mm=float(max(stale)),normal_turn_over_90=int(flip.sum()),degenerate=int((np.linalg.norm(m,axis=1)<1e-12).sum()))
    if label=='closed':assert max(err)<.001
pose(s,h,{})
info['reset']=check()
info['invalid_drivers']=[f.data_path for o in active.values() for f in o.data.shape_keys.animation_data.drivers if not f.driver.is_valid]
print('REPLAY',zero,info['reset'],info['invalid_drivers'],flush=True)
assert info['reset']<1e-5 and zero<1e-5 and not info['invalid_drivers']
out.write_text(json.dumps(info,ensure_ascii=False,indent=1),encoding='utf8')
print(json.dumps(info['profiles']),info['reset'],len(names))
