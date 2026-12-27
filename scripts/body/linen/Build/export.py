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
dg=b.context.evaluated_depsgraph_get()
updates=[]
for ob in objs:
    if ob.get("AT_role"):
        mesh=b.data.meshes.new_from_object(ob.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
        updates.append((ob.name,mesh,ob.matrix_world.copy()))
    else:ob.select_set(True)
for name,me,T in updates:
    ob=b.data.objects.new('Static '+name,me);sc.collection.objects.link(ob);ob.matrix_world=T;ob.select_set(True)
b.context.view_layer.objects.active=b.context.selected_objects[0]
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
for ob in meshes:
    if ob.data.materials[0].name.startswith(('I13 / Iris','I13 / White')):
        for a in list(ob.data.color_attributes):ob.data.color_attributes.remove(a)
# Convert the V9 skin/hair AO node stacks to a simple glTF vertex color input.
# The baked-in vertex colors stay intact. Cycles illumination is not exported.
for mat in b.data.materials:
    if not mat.node_tree: continue
    tree=mat.node_tree
    attr=next((n for n in tree.nodes if n.type=='VERTEX_COLOR' and n.layer_name in ('Linen','Pigment')),None)
    shader=next((n for n in tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
    if shader and any(n.type=='TEX_IMAGE' for n in tree.nodes):
        for link in list(shader.inputs['Emission Color'].links):tree.links.remove(link)
        shader.inputs['Emission Strength'].default_value=0
        continue
    if shader and not attr:
        for link in list(shader.inputs['Base Color'].links):tree.links.remove(link)
        shader.inputs['Base Color'].default_value=mat.diffuse_color
    if attr and shader:
        tree.links.new(attr.outputs[0],shader.inputs['Base Color'])
        for link in list(shader.inputs['Emission Color'].links):tree.links.remove(link)
        shader.inputs['Emission Strength'].default_value=0
b.ops.export_scene.gltf(filepath=str(target),export_format='GLB',use_selection=True,export_yup=True,export_morph=False,export_animations=False,export_cameras=False,export_lights=False)
b.ops.wm.read_factory_settings(use_empty=True)
b.ops.import_scene.gltf(filepath=str(target))
report['reimport']=stats([ob for ob in b.context.scene.objects if ob.type=='MESH'])
maps=[n.image.name for m in b.data.materials if m.node_tree for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image]
report['image_nodes']=maps
assert len(set(maps))>=4, maps
report['materials']=len(b.data.materials);report['painted_meshes']=sum(bool(m.color_attributes) for m in b.data.meshes);assert report['painted_meshes']>=170
report['units_match']=all(abs(a-bb)<.002 for a,bb in zip(report['evaluated']['dimensions_m'],report['reimport']['dimensions_m']))
report['triangles_match']=report['evaluated']['triangles']==report['reimport']['triangles']
(dest/'mesh-check.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(report)
assert report['units_match'] and report['triangles_match']
