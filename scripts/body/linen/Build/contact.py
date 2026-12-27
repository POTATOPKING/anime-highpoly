"""Inspect evaluated surfaces in world space. Pairs are explicit, not a blanket all-mesh test."""
import bpy as b,numpy as np,sys,json
from pathlib import Path
from mathutils.bvhtree import BVHTree
from mathutils import Vector
s=b.context.scene
target=Path(sys.argv[-1])
b.context.view_layer.update()
dg=b.context.evaluated_depsgraph_get()
names=['Bell • main skirt','Petticoat • tier 1','Petticoat • tier 2','Apron • fine cotton','Hem • flat braid','Apron • hem ruffles','Waist ribbon • satin','Stocking • sculpted leg','Stocking • sculpted leg.001','Pump • outsole','Pump • block heel','Atelier / Foot','Lining • shaped slip','Apron bow • ribbon','Apron bow • ribbon.001']
cache={}
def world(idx):
 if idx not in cache:
    obj=s.objects[names[idx]].evaluated_get(dg)
    mesh=obj.data
    a=np.empty((len(mesh.vertices),3),'f');mesh.vertices.foreach_get('co',a.ravel())
    T=np.array(obj.matrix_world)
    a=a@T[:3,:3].T+T[:3,3]
    cache[idx]=(a,mesh)
 return cache[idx]
def tree(idx):
 if idx not in trees:
    a,m=world(idx);trees[idx]=BVHTree.FromPolygons(a.tolist(),[f.vertices[:] for f in m.polygons])
 return trees[idx]
trees={};out={'names':names,'contacts':{},'bounds':{}}
for i,j in [(3,6),(0,6),(0,1),(0,2),(1,2),(0,3),(0,5),(4,1),(7,8),(7,2),(8,2),(3,1),(0,13),(0,14),(12,0)]:
 hits=tree(i).overlap(tree(j));row={'pairs':len(hits)}
 if hits:
    p,m=world(j);ids=set(t[1] for t in hits);v=p[[m.polygons[k].vertices[0] for k in ids]]
    row['xyz']=np.r_[v.min(0),v.max(0)].round(4).tolist()
 out['contacts'][f'{i}/{j}']=row
for i in range(len(names)):
 a,_=world(i);out['bounds'][names[i]]=np.r_[a.min(0),a.max(0)].round(5).tolist()
print([(k,v['pairs']) for k,v in out['contacts'].items()])
print([out['bounds'][names[i]] for i in [9,10,11]])
target.write_text(json.dumps(out,indent=1,ensure_ascii=False),encoding='utf8')
