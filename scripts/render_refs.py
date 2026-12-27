"""Blender background job. Render the isolated, visible static subject, never saving the source scene."""
from pathlib import Path
import sys, argparse, json
import bpy as b
import numpy as np
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ref_png import KINDS,VIEWS,require,pixels,png,digest

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('output',type=Path)
parser.add_argument('--size',type=int,default=1024)
parser.add_argument('--samples',type=int,default=12)
parser.add_argument('--center',type=float,nargs=3)
parser.add_argument('--scale',type=float)
parser.add_argument('--source',choices=['previous','proxy','target','review'],required=True)
a=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
require(b.app.background and b.data.filepath,'Open a saved scene in background mode')
require(128<=a.size<=4096 and a.samples>0,'Invalid resolution or samples')
s=b.context.scene
require(len(s.view_layers)==1,'Use an isolated scene with one view layer')
layer=b.context.view_layer
layer.update()
dep=b.context.evaluated_depsgraph_get()
bounds=[]
for o in layer.objects:
    if o.type in {'MESH','CURVE','SURFACE','FONT','CURVES'} and not o.hide_render and o.visible_get():
        ev=o.evaluated_get(dep)
        bounds.extend(tuple(ev.matrix_world @ Vector(x)) for x in ev.bound_box)
require(bounds,'No visible subject')
lo,hi=np.min(bounds,axis=0),np.max(bounds,axis=0)
center=Vector(a.center if a.center is not None else (lo+hi)/2)
scale=a.scale if a.scale is not None else 2.18*np.max(np.abs(np.asarray(bounds)-np.asarray(center)))
require(np.isfinite(scale) and scale>0,'Invalid frame size')
out=a.output.resolve()
out.mkdir(exist_ok=False,parents=True)
cam=b.data.objects.new('Reference camera',b.data.cameras.new('Ortho'))
s.collection.objects.link(cam)
s.camera=cam
cam.data.type='ORTHO'
cam.data.ortho_scale=scale
cam.data.clip_start=scale*.001
cam.data.clip_end=scale*8
r=s.render
r.engine='CYCLES'
r.resolution_x=r.resolution_y=a.size
r.resolution_percentage=100
r.pixel_aspect_x=r.pixel_aspect_y=1
r.use_border=False
r.use_compositing=False
r.use_sequencer=False
r.use_motion_blur=False
r.use_persistent_data=True
r.film_transparent=True
r.dither_intensity=0
r.image_settings.file_format='PNG'
r.image_settings.color_mode='RGBA'
r.image_settings.color_depth='16'
s.cycles.device='CPU'
s.cycles.max_bounces=3
if hasattr(s.cycles,'denoising_use_gpu'):s.cycles.denoising_use_gpu=False
clay=b.data.materials.new('Ref neutral clay')
clay.use_nodes=True
bs=clay.node_tree.nodes.get('Principled BSDF')
bs.inputs['Base Color'].default_value=(.48,.48,.48,1)
bs.inputs['Roughness'].default_value=.61
depth=b.data.materials.new('Ref linear axial depth')
depth.use_nodes=True
n=depth.node_tree.nodes
link=depth.node_tree.links.new
pos=n.new('ShaderNodeNewGeometry')
sub=n.new('ShaderNodeVectorMath');sub.operation='SUBTRACT';sub.inputs[1].default_value=center
link(pos.outputs['Position'],sub.inputs[0])
dot=n.new('ShaderNodeVectorMath');dot.operation='DOT_PRODUCT'
link(sub.outputs[0],dot.inputs[0])
affine=n.new('ShaderNodeMath');affine.operation='MULTIPLY_ADD'
affine.inputs[1].default_value=1/scale;affine.inputs[2].default_value=.5
link(dot.outputs['Value'],affine.inputs[0])
emit=n.new('ShaderNodeEmission')
link(affine.outputs[0],emit.inputs[0])
link(emit.outputs[0],n.get('Material Output').inputs[0])
directions=[(0,-1,0),(1,0,0),(0,1,0)]
info=dict(source=a.source,scene=Path(b.data.filepath).name,projection='orthographic',
          center=list(center),scale=float(scale),meters_per_unit=s.unit_settings.scale_length if s.unit_settings.system!='NONE' else None,
          views=VIEWS,outward=directions,up=[0,0,1],size=a.size,
          depth='linear16; background 0; near white; signed offset toward camera = (gray/65535 - 0.5) * scale',
          mask_iou={},sha256={})
masks={}
for kind,material in zip(KINDS,(None,clay,depth)):
    layer.material_override=material
    if kind=='Clay':
        # Soft, directionally neutral illumination irrespective of original studio lights.
        for obj in list(layer.objects):
            if obj.type=='LIGHT':obj.hide_render=True
        world=b.data.worlds.new('Clay fill')
        world.use_nodes=True
        world.node_tree.nodes.get('Background').inputs[0].default_value=(.7,.7,.7,1)
        world.node_tree.nodes.get('Background').inputs[1].default_value=.76
        fill=b.data.lights.new('View fill','AREA')
        fill.energy=6.5*scale**2;fill.size=scale
        eye=b.data.objects.new('Camera fill',fill);s.collection.objects.link(eye)
        s.world=world
        for i,(dx,dy,dz,power) in enumerate([(-.6,-1,1,10),(.9,.45,.7,7),(-.65,.9,.32,4)]):
            lamp=b.data.lights.new('Ref softbox','AREA')
            lamp.energy=power*scale**2;lamp.size=.74*scale
            o=b.data.objects.new('Softbox',lamp);s.collection.objects.link(o)
            v=Vector((dx,dy,dz));o.location=center+v*scale
            o.rotation_euler=(-v).to_track_quat('-Z','Y').to_euler()
    if kind=='Depth':
        s.view_settings.view_transform='Raw'
        s.view_settings.look='None';s.view_settings.exposure=0;s.view_settings.gamma=1
        s.cycles.pixel_filter_type='BOX'
        s.cycles.use_adaptive_sampling=False
        s.cycles.max_bounces=0
    s.cycles.samples=1 if kind=='Depth' else a.samples
    s.cycles.use_denoising=kind!='Depth'
    panels=[]
    for name,axis in zip(VIEWS,directions):
        v=Vector(axis)
        cam.location=center+3*scale*v
        cam.rotation_euler=(-v).to_track_quat('-Z','Y').to_euler()
        if kind=='Clay':
            eye.location=center+v*scale
            eye.rotation_euler=cam.rotation_euler
        dot.inputs[1].default_value=v
        tmp=out/(kind+'_'+name+'.png')
        r.filepath=str(tmp)
        b.ops.render.render(write_still=True)
        buf=pixels(tmp);alpha=buf[:,:,3]
        mask=alpha>.5
        require(mask.any() and not (mask[[0,-1]].any() or mask[:,[0,-1]].any()),name+' empty or clipped; increase --scale or isolate subject')
        if kind=='Color':
            masks[name]=mask
        else:
            other=masks[name]
            iou=float(np.count_nonzero(other & mask)/np.count_nonzero(other | mask))
            info['mask_iou'][name+'_'+kind]=round(iou,6)
            require(iou>.88,name+' material coverage changed; inspect alpha cards or geometry')
        if kind=='Depth':
            d=np.where(mask,buf[:,:,0],0)
            require(d[mask].min()>0 and d[mask].max()<1 and np.ptp(d[mask])>.005,'Depth clipped or flat')
            panels.append(d)
        else:
            rgb=np.clip(buf[:,:,:3]+(1-alpha[:,:,None]),0,1)
            if kind=='Clay':rgb=np.repeat(rgb.mean(axis=2,keepdims=True),3,axis=2)
            panels.append(rgb)
        png(tmp,panels[-1])
    path=out/(kind+'.png')
    png(path,np.concatenate(panels,axis=1))
    info['sha256'][kind]=digest(path)
(out/'refs.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
print('REFERENCES OK',info['mask_iou'])
