"""Compare the untouched head against the baseline and exercise live controls, without resaving."""
import sys,bpy as b,json,hashlib,numpy as np
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent))
from restore import controller,change,restore
src,out=sys.argv[sys.argv.index('--')+1:][:2]
s=b.context.scene
def signature():
    record={}
    for o in b.context.scene.objects:
        c=o.users_collection[0].name[:2]
        if o.type not in ('MESH','CURVE') or not c.isdigit() or 10<=int(c)<=20:continue
        h=hashlib.sha256()
        h.update(np.asarray(o.matrix_world,dtype='f').tobytes())
        if o.type=='MESH':
            x=np.empty((len(o.data.vertices),3),'f');o.data.vertices.foreach_get('co',x.ravel());h.update(x.tobytes())
        else:
            for sp in o.data.splines:
                h.update(np.array([list(p.co) for p in sp.points]+[list(p.co) for p in sp.bezier_points],dtype='f').tobytes())
        h.update(str([m.name for m in o.data.materials if m]).encode())
        record[o.name]=h.hexdigest()
    return record
ctrl=controller();orig=json.loads(s['AT_saved'])
assert len(orig)==32 and all(abs(ctrl[k]-v)<.00001 for k,v in orig.items())
objs=[o for o in s.objects if o.get('AT_role')]
form=next(o for o in objs if o['AT_role']=='form');form.hide_set(False)
dg=b.context.evaluated_depsgraph_get()
def coords(o):
    m=o.evaluated_get(dg).data
    a=np.empty((len(m.vertices),3),'f');m.vertices.foreach_get('co',a.ravel())
    return a@np.array(o.matrix_world)[:3,:3].T
def move(o,a):
    return float(np.linalg.norm((coords(o)-a),axis=1).max()*230)
r=dict(objects=len(objs),keys={},drivers=0,invalid=[],missing=[],links=[o.name for o in s.objects if o.library],form_vertices=len(form.data.vertices))
for im in b.data.images:
    if im.source=='FILE' and im.users and not im.packed_file:r['missing'].append([im.name,im.filepath])
for o in objs:
    if not o.data.shape_keys:continue
    for f in o.data.shape_keys.animation_data.drivers:
        r['drivers']+=1
        if not f.is_valid or f.driver.variables[0].targets[0].id!=ctrl:r['invalid'].append([o.name,f.data_path])
def vcheck(what):
    return [o.name+' '+k.name for o in objs if o.data.shape_keys for k in list(o.data.shape_keys.key_blocks)[1:] if abs(k.value-what[k.name])>1e-4]
r['original_errors']=vcheck(orig)
head=signature()
neutral={k:0. for k in orig}
change(neutral)
r['zero_errors']=vcheck(neutral)
for key in orig:
    group=[o for o in objs if o!=form and o.data.shape_keys and key in o.data.shape_keys.key_blocks]
    def magnitude(o):
        keys=o.data.shape_keys.key_blocks
        a=np.empty(len(keys[0].data)*3,'f');x=np.empty_like(a)
        keys[0].data.foreach_get('co',a);keys[key].data.foreach_get('co',x)
        return np.max(abs(a-x))
    obj=max((o for o in group if o.type=='MESH'),key=magnitude)
    start=coords(obj);start2=coords(form) if key.startswith('B') else None
    change({key:.65})
    T=dict(active=len(group),sample=obj.name,visible_mm=move(obj,start))
    if start2 is not None:T.update(form_mm=move(form,start2))
    T['responsive']=all(abs(o.data.shape_keys.key_blocks[key].value-.65)<1e-5 for o in group)
    r['keys'][key]=T
    change({key:0.})
    T['return_mm']=move(obj,start)
    print(key,T,flush=True)
restore()
r['restored_errors']=vcheck(orig)
r['protected']=len(head)
b.ops.wm.open_mainfile(filepath=str(Path(src).resolve()),load_ui=False)
base=signature()
r['changed_protected']=[k for k in set(base)|set(head) if base.get(k)!=head.get(k)]
r['verified']=all(v['visible_mm']>.001 and v.get('form_mm',1)>.001 and v['responsive'] and v['return_mm']<.001 for v in r['keys'].values()) and not any(r[k] for k in ('changed_protected','invalid','zero_errors','restored_errors','original_errors','missing','links'))
Path(out).write_text(json.dumps(r,indent=1,ensure_ascii=False),encoding='utf8')
print('Validation',r['verified'],r['drivers'],r['protected'])
assert r['verified']
