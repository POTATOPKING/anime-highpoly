"""Blender: validate a saved sweep layer and test all its control channels in memory."""
import bpy as b,json,sys
import numpy as np
from pathlib import Path
def snap(obs):
    b.context.view_layer.update()
    g=b.context.evaluated_depsgraph_get();d={}
    for ob in obs:
        m=ob.evaluated_get(g).data
        a=np.empty((len(m.vertices),3),'f');m.vertices.foreach_get('co',a.ravel())
        if not np.isfinite(a).all():raise ValueError(ob.name)
        d[ob.name]=a
    return d
def validate(sweeps):
    s=b.context.scene;MM=s.unit_settings.scale_length*1000.
    obs=[s.objects['Flow '+L['id']] for L in sweeps['locks']]
    if not obs:raise ValueError('no sweeps')
    base=snap(obs)
    err=[];fibers=0
    for ob,L in zip(obs,sweeps['locks']):
        sk=ob.data.shape_keys
        assert len(sk.key_blocks)==15 and len(sk.animation_data.drivers)==14 and all(f.driver.is_valid for f in sk.animation_data.drivers)
        m=ob.data;r=int(m['sections']);n=int(m['ring']);fibers+=int(m['filaments'])
        a=np.empty((len(m.vertices),3),'f');m.vertices.foreach_get('co',a.ravel())
        ring=a[:n*r].reshape(r,n,3)
        C=(ring[:,0].astype(float)+ring[:,n//2])*.5
        err.append(np.linalg.norm(C-np.asarray(L['center']),axis=1).max()*MM)
    assert max(err)<.005
    keys=sorted(k for k in obs[0].keys() if k[:2].isdigit())
    result=dict(locks=len(obs),center_max_mm=float(max(err)),filaments=fibers,tests={})
    for key in keys:
        for ob in obs:
            ob[key]=ob[key]+(-1 if ob[key]>0 else 1);ob.update_tag()
        moved=snap(obs);main=[];fine=[]
        for ob,L in zip(obs,sweeps['locks']):
            a=moved[ob.name]-base[ob.name];n=ob.data['ring']*ob.data['sections']
            main.append(float(np.linalg.norm(a[:n],axis=1).max()*MM))
            if n<len(a):fine.append(float(np.linalg.norm(a[n:],axis=1).max()*MM))
            ob[key]=float(L.get('settings',{}).get(key,0));ob.update_tag()
        result['tests'][key]=dict(changed=sum(i>1e-5 for i in main),with_fine_motion=sum(i>1e-6 for i in fine),min_mm=min(main),max_mm=max(main))
        assert min(main)>1e-5 and min(fine,default=1)>1e-6,key
    reset=snap(obs)
    result['reset_max_mm']=max(float(np.abs(base[n]-reset[n]).max()*MM) for n in base)
    assert result['reset_max_mm']<.0001
    return result
if __name__=='__main__':
    src,dst=map(Path,sys.argv[sys.argv.index('--')+1:][:2])
    result=validate(json.loads(src.read_text(encoding='utf8')))
    dst.write_text(json.dumps(result,ensure_ascii=False,indent=1),encoding='utf8')
    print('Verified',result['locks'],result['reset_max_mm'])
