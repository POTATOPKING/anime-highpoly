"""World mesh section widths in design pixels. Run in a disposable Blender process."""
import bpy as b,numpy as np,sys,json
from pathlib import Path
src,dst=sys.argv[sys.argv.index('--')+1:][:2]
def sample():
    dg=b.context.evaluated_depsgraph_get()
    def ranges(names,rows,axis):
        pairs=[]
        for name in names:
            o=b.context.scene.objects[name].evaluated_get(dg)
            m=o.data;T=np.array(o.matrix_world)
            v=np.empty((len(m.vertices),3),'f');m.vertices.foreach_get('co',v.ravel())
            v=(v@T[:3,:3].T+T[:3,3])*100
            e=np.empty((len(m.edges),2),'i');m.edges.foreach_get('vertices',e.ravel());pairs.append(v[e])
        a,c=np.concatenate(pairs).transpose(1,0,2);lo=np.minimum(a[:,2],c[:,2]);hi=np.maximum(a[:,2],c[:,2])
        def width(r):
            z=841-(r+.5)
            mask=(lo<=z)&(hi>z);p=a[mask];d=c[mask]-p
            x=p[:,axis]+(z-p[:,2])/d[:,2]*d[:,axis]
            return float(np.ptp(x)) if len(x) else None
        return [width(r) for r in rows]
    def both(name):return [name,name+'.001']
    legs=both('Stocking • sculpted leg')
    return {'puff':ranges(both('Puff • gathered satin')+both('Sleeve • armband'),range(245,301),0),'waist':ranges(['Waist • silk bodice'],range(317,345),0),'legs':ranges(legs,range(532,758),0),'depth':ranges(legs,range(532,758),1)}
new=sample()
b.ops.wm.open_mainfile(filepath=str(Path(src).resolve()),load_ui=False)
Path(dst).write_text(json.dumps({'V14':sample(),'V15':new},indent=1))
