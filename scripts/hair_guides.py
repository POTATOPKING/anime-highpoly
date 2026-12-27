"""Build editable HairMesh 1.2 guides from paired rails in Blender space."""
from bl_ext.user_default.hairmesh.core import model, groups, walls, edit, rows, convert, hairmesh_io, curves
from bl_ext.user_default.hairmesh.core.vec3 import Vec3
def hairwalls(pairs,save,step=.045):
    P=model.Project(name='Locks')
    P.settings.step=step
    for name,left,right in pairs:
        group=groups.createGroup(P,name=name)
        cs=[]
        for rail in (left,right):
            c=edit.makeCurve(P,group.id)
            c.anchors=[edit.newAnchor(P,Vec3(x,z,-y)) for x,y,z in rail]
            curves.rebuildCurve(P,c)
            cs.append(c)
        w=walls.makeSurface(P,*cs)
        w.p.update(segs=6,bulge=.15)
    T=rows.buildRowTables(P).T
    meshes=convert.convert_groups(P,T)
    hairmesh_io.write_project(str(save),P)
    result=[([(p.x,-p.z,p.y) for p in m.data.pos],m.data.faces) for m in meshes]
    assert len(result)==len(pairs) and all(f for v,f in result)
    return result
