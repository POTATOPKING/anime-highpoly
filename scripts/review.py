import bpy as b,sys,math,os
from mathutils import Vector
from pathlib import Path
folder=Path(b.data.filepath).parent
s=b.context.scene
assert b.app.background and s.get('design','').startswith('Celeste /')
s.render.use_persistent_data=True
s.cycles.use_denoising=True
s.cycles.denoiser='OPENIMAGEDENOISE'
if hasattr(s.cycles,'denoising_use_gpu'):s.cycles.denoising_use_gpu=False
def render(tag,angle,z,size,w,h,k=0):
    c=s.camera;a=math.radians(angle)
    c.location=(0,0,z+24) if tag=="Crown" else (20*math.sin(a),-20*math.cos(a),z+k)
    c.rotation_euler=(Vector((0,0,z))-c.location).to_track_quat('-Z','Y').to_euler()
    c.data.ortho_scale=size;s.render.resolution_x=w;s.render.resolution_y=h
    s.render.filepath=str(folder/(tag+'.png'))
    b.ops.render.render(write_still=True)
try:
    if 'gpu' not in sys.argv:raise RuntimeError()
    p=b.context.preferences.addons['cycles'].preferences;p.compute_device_type='OPTIX';p.get_devices()
    for d in p.devices:d.use=d.type=='OPTIX'
    if any(d.use for d in p.devices):s.cycles.device='GPU'
except Exception:pass
if 'crown' in sys.argv:
    render('Crown',0,1,4.9,464,464)
elif 'draft' in sys.argv:
    s.cycles.samples=3
    render('review',18,.48,4.75,552,640,1.3)
    render('turn',-34,-4.55,15.4,360,720)
    render('back',152,.48,4.75,432,500)
else:
    s.cycles.samples=9
    render('Portrait',15,.235,5.41,960,1120,1.12)
    render('Full',-16,-4.57,15.52,736,1536,.64)
    s.cycles.samples=4
    for a in (0,45,90,135,180,225,270,315):
        render('View_%03d'%a,a,-4.54,15.46,360,720)
    render('Crown',0,1,4.9,464,464)
    render('Profile',77,.29,5.21,640,724,.1)
