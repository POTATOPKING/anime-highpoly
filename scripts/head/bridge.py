"""Export evaluated or basis coordinates, apply presets and verified fits on a new copy."""
import sys,json,hashlib
from pathlib import Path
import bpy as b,numpy as np

def coords(data):
    p=np.empty((len(data),3),dtype='f');data.foreach_get('co',p.ravel());return p
def topo(mesh):
    a=np.empty(len(mesh.loops),'i');mesh.loops.foreach_get('vertex_index',a)
    return hashlib.sha256(a.tobytes()+coords(mesh.vertices).tobytes()).hexdigest()
def data(s,obj):
    c=s.objects[s['head_control']];props=json.loads(s['head_params'])
    return c,props
def pose(s,obj,values):
    c,props=data(s,obj)
    if not isinstance(values,dict) or not set(values)<=set(props):raise ValueError('unknown preset or control')
    for k,name in props.items():
        v=values.get(k,0.)
        if type(v) not in (float,int) or not (0 if k=='blink' or k.startswith('fit') else -1)<=v<=1: raise ValueError('out of bounds '+k)
        c[name]=float(v)
    c.update_tag();b.context.view_layer.update()
def dump(s,obj,out):
    mesh=obj.data;T=np.asarray(obj.matrix_world);scale=s.unit_settings.scale_length*1000
    P=coords(mesh.vertices);F=np.empty((len(mesh.loop_triangles),3),'i');mesh.loop_triangles.foreach_get('vertices',F.ravel())
    payload=dict(basis=(P@T[:3,:3].T+T[:3,3])*scale,faces=F,signature=topo(mesh),obj=obj.name,T=T,mm=scale)
    if 'head_params' in s:
        c,props=data(s,obj)
        for k,name in props.items():
            block=mesh.shape_keys.key_blocks.get(name)
            if block:payload['d_'+k]=(coords(block.data)-P)@T[:3,:3].T*scale
    if len(obj.modifiers):raise ValueError('Export an unmodified control mesh')
    dg=b.context.evaluated_depsgraph_get()
    payload['evaluated']=(coords(obj.evaluated_get(dg).data.vertices)@T[:3,:3].T+T[:3,3])*scale
    np.savez(out,**payload)
def applyfit(s,obj,fit):
    m=obj.data
    if len(obj.modifiers):raise ValueError('requires plain control mesh')
    with np.load(fit,allow_pickle=False) as d:
        if str(d['signature'])!=topo(m) or not np.allclose(d['T'],np.asarray(obj.matrix_world)) or abs(float(d['mm'])-s.unit_settings.scale_length*1000)>1e-5:raise ValueError('source mesh, transform or units changed')
        delta=d['delta_mm']
        if not np.isfinite(delta).all() or delta.shape!=(len(m.vertices),3):raise ValueError('invalid delta')
        result=coords(m.vertices)+delta@np.linalg.inv(d['T'][:3,:3]).T/d['mm']
    if not m.shape_keys:obj.shape_key_add(name='Basis',from_mix=False)
    if not m.shape_keys.use_relative:raise ValueError('requires relative shapes')
    key=obj.shape_key_add(name='RBF • 局部拟合',from_mix=False)
    key.data.foreach_set('co',result.astype('f').ravel());key.value=1.;obj.active_shape_key_index=len(m.shape_keys.key_blocks)-1
    if 'head_params' in s:
        c,props=data(s,obj);num=len(props)+1;name=f'{num:02} 局部拟合'
        props['fit'+str(num)]=name;c[name]=1.;c.id_properties_ui(name).update(min=0.,max=1.,default=0.)
        s['head_params']=json.dumps(props,ensure_ascii=False)
        key.name=name;driver=key.driver_add('value').driver;driver.type='AVERAGE'
        v=driver.variables.new();v.type='SINGLE_PROP';v.targets[0].id=c;v.targets[0].data_path='["'+name+'"]'
    b.context.view_layer.update()
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('scene');p.add_argument('output',type=Path)
    p.add_argument('--object');p.add_argument('--preset',type=Path);p.add_argument('--fit',type=Path)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    if a.output.exists() or a.output.suffix not in ('.npz','.blend'):p.error('use a new .npz or .blend')
    b.ops.wm.open_mainfile(filepath=str(Path(a.scene).resolve()),use_scripts=False,load_ui=False)
    s=b.context.scene
    obj=s.objects[a.object] if a.object else next(o for o in s.objects if o.name.startswith('Head •'))
    if a.preset:pose(s,obj,json.loads(a.preset.read_text(encoding='utf-8-sig')))
    if a.fit:applyfit(s,obj,a.fit)
    if a.output.suffix=='.npz':dump(s,obj,a.output)
    else:
        b.context.preferences.filepaths.save_version=0
        b.ops.wm.save_as_mainfile(filepath=str(a.output.resolve()),compress=True,relative_remap=True)
    print(a.output, obj.name,len(obj.data.vertices))
