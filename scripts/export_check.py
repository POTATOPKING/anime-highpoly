"""Run on a saved, trusted static Blender scene in a separate background process."""
import bpy as b,sys,json,math
from mathutils import Vector
from pathlib import Path
if not b.app.background or not b.data.filepath:raise RuntimeError('Run in background with a saved blend')
dest=Path(sys.argv[sys.argv.index('--')+1]).resolve()
dest.mkdir(exist_ok=True,parents=True)
target=dest/(Path(b.data.filepath).stem+'.glb')
if target.exists():raise FileExistsError(target)
sc=b.context.scene
objs=[o for o in sc.objects if o.type in ('MESH','CURVE','SURFACE','FONT') and not o.hide_render and o.visible_get()]
if not objs or any(o.find_armature() for o in objs):raise ValueError('Use a visible static scene without rigs')
report={'blender':b.app.version_string,'source':Path(b.data.filepath).name,'parts':len(objs),'control_mesh_vertices':sum(len(o.data.vertices) for o in objs if o.type=='MESH'),'curves':sum(o.type=='CURVE' for o in objs),'subdivision':0}
for ob in objs:
    for mod in ob.modifiers:
        if mod.type=='SUBSURF':
            if mod.render_levels>3: raise ValueError('Review subdivision budget above 3 before export')
            mod.levels=mod.render_levels;report['subdivision']+=1
b.context.view_layer.update()
b.ops.object.select_all(action='DESELECT')
for ob in objs:ob.select_set(True)
b.context.view_layer.objects.active=objs[0]
b.ops.object.convert(target='MESH')
meshes=list(b.context.selected_objects)
def stats(meshes):
    corners=[ob.matrix_world @ Vector(p) for ob in meshes for p in ob.bound_box]
    return dict(meshes=len(meshes),triangles=sum(len(ob.data.loop_triangles) for ob in meshes),
                vertices=sum(len(ob.data.vertices) for ob in meshes),
                dimensions_m=[round((max(a)-min(a))*b.context.scene.unit_settings.scale_length,5) for a in zip(*corners)])
b.context.view_layer.update()
report['evaluated']=stats(meshes)
if not all(len(o.data.polygons)>0 for o in meshes):raise ValueError('Empty mesh')
if not all(math.isfinite(x) for ob in meshes for x in ob.dimensions):raise ValueError('Invalid bounds')
from mathutils import Matrix
factor=sc.unit_settings.scale_length if sc.unit_settings.system!='NONE' else 1
worlds=[(ob,ob.matrix_world.copy()) for ob in meshes]
for ob,matrix in worlds:
    ob.parent=None
    ob.matrix_world=Matrix.Scale(factor,4) @ matrix
sc.unit_settings.scale_length=1
b.context.view_layer.update()
b.ops.export_scene.gltf(filepath=str(target),export_format='GLB',use_selection=True,export_yup=True,export_animations=False,export_cameras=False,export_lights=False)
b.ops.wm.read_factory_settings(use_empty=True)
b.ops.import_scene.gltf(filepath=str(target))
report['reimport']=stats([ob for ob in b.context.scene.objects if ob.type=='MESH'])
report['materials']=len(b.data.materials)
report['units_match']=all(abs(a-bb)<.002 for a,bb in zip(report['evaluated']['dimensions_m'],report['reimport']['dimensions_m']))
report['triangles_match']=report['evaluated']['triangles']==report['reimport']['triangles']
(dest/'mesh-check.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(report)
assert report['units_match'] and report['triangles_match']
