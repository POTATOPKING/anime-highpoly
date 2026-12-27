"""Headless Cycles matched plates, with reused V14 studio."""
from pathlib import Path
import sys, math, json,bpy as b
from mathutils import Vector
s=b.context.scene
folder,prefix,S,scale,*args=sys.argv[sys.argv.index('--')+1:]
d=Path(folder);d.mkdir(exist_ok=True,parents=True)
s.render.engine='CYCLES';s.render.image_settings.file_format='PNG'
s.render.use_persistent_data=True;s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE'
s.cycles.samples=int(S);s.cycles.seed=1729;s.cycles.device='CPU'
s.cycles.denoising_use_gpu=False
s.render.resolution_percentage=100
views={'Front':(0,3.615,8.41,960,1920,0),'Side':(90,3.615,8.41,960,1920,0),'Back':(180,3.615,8.41,960,1920,0),'Hero':(27,3.615,8.41,1112,1920,5),'Dress':(0,4.79,3.30,1400,1260,1),'Bows':(166,4.47,3.31,1400,1110,4),'Low':(-45,4.35,3.55,1380,980,-12),'Sleeve':(29,5.36,2.13,1160,1020,3,.36),'Leg':(-18,1.99,3.86,944,1464,0),'Boot':(80,1.88,4,900,1520,0)}
views.update({'Form':(0,3.26,7.05,1060,1800,0),'FormSide':(90,3.26,7.05,1060,1800,0),'FormTurn':(-32,3.26,7.05,1060,1800,4)})
clay=b.data.materials.new('QA neutral');clay.use_nodes=True
p=clay.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(.53,.49,.46,1);p.inputs['Roughness'].default_value=.65
meta={'samples':s.cycles.samples,'seed':s.cycles.seed,'backend':s.cycles.device,'studio':[s.view_settings.view_transform,s.view_settings.look,s.view_settings.exposure,s.world.name], 'lights':{o.name:[list(o.location),list(o.rotation_euler),o.data.energy,list(o.data.color)] for o in s.objects if o.type=='LIGHT'},'views':{}}
for key in args:
 name=key.replace('Clay','');a,z,sz,w,h,el,*X=views[name]
 if key.startswith('Form'):
    for o in s.objects:
        if o.type in ('MESH','CURVE'):o.hide_render=not o.name.startswith("AT | Form")
 b.context.view_layer.material_override=clay if key.startswith("Clay") else None
 a=math.radians(a);r=math.radians(el);v=Vector((math.sin(a)*math.cos(r),-math.cos(a)*math.cos(r),math.sin(r)))*18
 cam=s.camera;cam.location=Vector((X[0] if X else 0,0,z))+v;cam.rotation_euler=(-v).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=sz;cam.data.type='ORTHO'
 s.render.resolution_x=int(w*float(scale));s.render.resolution_y=int(h*float(scale))
 s.render.filepath=str(d/(prefix+key+'.png'));b.context.view_layer.update()
 meta['views'][key]=[list(cam.location),list(cam.rotation_euler),cam.data.ortho_scale,s.render.resolution_x,s.render.resolution_y]
 b.ops.render.render(write_still=True)
 (d/(prefix+'-Shots.json')).write_text(json.dumps(meta,indent=1))
