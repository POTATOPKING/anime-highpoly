"""Extract selected row-major quad panels, coordinates in scene units. Run on the V14 studio."""
import bpy as b,numpy as np,sys,json
from pathlib import Path
d=Path(sys.argv[-1])
grids={'bib':('Apron • fine cotton', 95),'sleeveL':('Puff • gathered satin',112),'sleeveR':('Puff • gathered satin.001',112),'tierA':('Petticoat • tier 1',640),'tierB':('Petticoat • tier 2',640),'shell':('Bell • main skirt',300)}
r={}
for k,(n,cols) in grids.items():
 o=b.data.objects[n]
 a=np.array([o.matrix_world@p.co for p in o.data.vertices])
 print(n,len(a),list(o.data.polygons[0].vertices),flush=True)
 width=max(o.data.polygons[0].vertices)-1
 assert len(a)%width==0
 r[k]=a.reshape(-1,width,3)
 print(k,r[k].shape,np.round(r[k][[0,-1],:,:].mean(1),2), np.round(r[k][[0,-1],0],2),flush=True)
np.savez_compressed(d/'Block.npz',**r)
