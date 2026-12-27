"""Create a standalone, packed orthographic guide scene with the registered expected render and its mandatory ink target."""
import sys, json, argparse, hashlib
from pathlib import Path
import bpy as b
import numpy as np
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ref_png import KINDS as BASE_KINDS,VIEWS,require,pixels,png,digest

KINDS=BASE_KINDS+('Expected','Ink')
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('folder',type=Path,help='Registered Color, Clay, Depth, Expected and Ink PNGs')
parser.add_argument('work',type=Path,help='New folder; never replaces a source file')
parser.add_argument('--origins',nargs=3,choices=['provided','generated','estimated'],
                    help='Color, clay and relative depth provenance for external plates')
parser.add_argument('--targets',type=Path,help='Directory of the independently registered Expected.png and Ink.png')
parser.add_argument('--span',type=float,default=1.0,help='Long edge of a single external panel in Blender units')
a=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
require(b.app.background,'Use background Blender only')
root=a.folder.resolve()
out=a.work.resolve()
meta=root/'refs.json'
native=meta.is_file()
targets=a.targets.resolve() if a.targets else root
if native:
    require(targets!=root,'Use --targets for independent Expected.png and Ink.png, separate from model diagnostics')
files=[(root if k in BASE_KINDS else targets)/(k+'.png') for k in KINDS]
for path in files:
    require(path.is_file(),f'Missing required plate: {path.name}')
hashes={k:digest(f) for k,f in zip(KINDS,files)}
require(len(set(hashes.values()))==len(KINDS),'Duplicate plates')

center=Vector((0,0,0))
scale=a.span
axes=[(0,-1,0),(1,0,0),(0,1,0)]
if native:
    data=json.loads(meta.read_text(encoding='utf8'))
    require(data['sha256']=={k:hashes[k] for k in BASE_KINDS},'Plate changed since rendering; rerender or import edited plates as external')
    require(data['source'] in ('proxy','target','previous'),'Review images cannot be used as independent targets')
    require(data['projection']=='orthographic' and data['views']==list(VIEWS)
            and data['outward']==list(map(list,axes)) and data['up']==[0,0,1],'Camera mismatch')
    center=Vector(data['center'])
    scale=float(data['scale'])
    origins=[data['source']]*len(BASE_KINDS)
else:
    require(a.origins,'External plates need --origins for each image')
    origins=a.origins
origins=origins+['stage 1 group 2 / expected render','stage 1 group 5 / tracing of Expected']
require(scale>0 and np.isfinite(scale),'Check span')
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
if native and data.get('meters_per_unit'):
    s.unit_settings.system='METRIC'
    s.unit_settings.scale_length=data['meters_per_unit']
s.view_settings.view_transform='Standard'
report=dict(sha256=hashes,origins=dict(zip(KINDS,origins)),span=scale,center=list(center),
            depth_mode='known scene geometry' if native else 'relative only',panels={},warnings=[])
report['target_pair']={'source':hashes['Expected'],'ink':hashes['Ink'],'views':list(VIEWS),
                       'angles':[0,90,180],'semantic_review':'Check original second-group views, registration and user approval separately'}
report['base_role']='geometry diagnostics only' if native else 'external calibration'
report['default_layer']='Ink'
# Validate all aligned panels before creating any output directory.
seen={}
for kind,f in zip(KINDS,files):
    raw=pixels(f)
    H,W=raw.shape[:2]
    require(W%3==0 and min(H,W//3)>=64,'Use three equal columns, each at least 64 px')
    if kind==KINDS[0]: canvas=(W,H)
    require((W,H)==canvas,'Match all five canvases without stretching')
    for j,view in enumerate(VIEWS):
        key=kind+'_'+view
        part=raw[:,j*(W//3):(j+1)*(W//3)]
        rgb=np.clip(part[:,:,:3]+((1-part[:,:,3:4]) if kind!='Depth' else 0),0,1)
        lum=rgb.mean(axis=2)
        require(np.isfinite(lum).all() and np.ptp(lum)>.025,'Empty image: '+key)
        signature=hashlib.sha256(np.rint(rgb*65535).astype('uint16').tobytes()).hexdigest()
        require(signature not in seen,'Repeated panel: '+key+' / '+seen.get(signature,''))
        seen[signature]=key
        if kind=='Ink':
            require(np.percentile(lum,75)>.8 and np.mean(lum<.48)>.0002,
                    'Use black strokes on a white or transparent ground: '+key)
            require(np.mean(rgb.max(2)-rgb.min(2))<.035,'Use monochrome ink: '+key)
    del raw,part,rgb,lum
out.mkdir(parents=True,exist_ok=False)
parts=out/'Panels';parts.mkdir()
dims=None
guides=b.data.collections.new('References')
s.collection.children.link(guides)
guides.hide_render=True
for kind,f in zip(KINDS,files):
    group=b.data.collections.new(kind)
    guides.children.link(group)
    group.hide_viewport=kind!='Ink'
    group.hide_render=True
    raw=pixels(f)
    H,W=raw.shape[:2]
    require(W%3==0 and min(H,W//3)>=64,'Use three equal columns, each at least 64 px')
    w=W//3
    if dims is None:dims=(w,H)
    require(dims==(w,H),'Match all five canvases without stretching')
    if native:require(w==H==data['size'],'Resolution mismatch')
    digests=set()
    for j,(name,axis) in enumerate(zip(VIEWS,axes)):
        key=kind+'_'+name
        buf=raw[:,j*w:(j+1)*w,:]
        alpha=buf[:,:,3:4]
        rgb=np.clip(buf[:,:,:3]+((1-alpha) if kind!='Depth' else 0),0,1)
        lum=rgb.mean(axis=2)
        require(np.isfinite(lum).all() and np.ptp(lum)>.025,'Empty image: '+key)
        sig=hashlib.sha256(lum.tobytes()).hexdigest()
        if kind=='Depth':
            fg=lum>.025
            if not native and (fg[0].any() or fg[-1].any() or fg[:,0].any() or fg[:,-1].any()):
                report['warnings'].append(key+' depth touches border. Check frame or black level before tracing.')
        require(sig not in digests,'Identical columns: '+key)
        digests.add(sig)
        if kind=='Depth':
            require(np.mean(rgb.max(axis=2)-rgb.min(axis=2))<.025,'Use monochrome near-white depth, not a normal map')
            require(np.median(np.r_[lum[0],lum[-1]])<.08,'Use black depth background and bright near surfaces')
            require(np.unique(np.round(lum*65535)).size>32,'Depth is a mask or has insufficient tonal range')
        elif kind=='Clay':
            if np.mean(rgb.max(axis=2)-rgb.min(axis=2))>.06:
                report['warnings'].append(key+' has strong chroma; verify neutral clay')
        path=parts/(key+'.png')
        png(path,lum if kind=='Depth' else rgb)
        img=b.data.images.load(str(path),check_existing=False)
        if kind=='Depth':img.colorspace_settings.name='Non-Color'
        img.pack()
        o=b.data.objects.new(key,None)
        group.objects.link(o)
        o.empty_display_type='IMAGE';o.data=img
        o.empty_display_size=scale
        o.empty_image_depth='BACK';o.empty_image_side='FRONT'
        o.show_empty_image_perspective=False
        o.show_empty_image_orthographic=True
        o.show_empty_image_only_axis_aligned=True
        o.empty_image_offset=(-.5,-.5)
        v=Vector(axis)
        o.location=center-.56*scale*v
        o.rotation_euler=(-v).to_track_quat('-Z','Y').to_euler()
        o.hide_render=True;o.hide_select=True
        o['source']=origins[KINDS.index(kind)]
        report['panels'][key]=[w,H]
        if kind=='Depth' and native:
            # Sample real, visible surfaces for section checks. No meshes on inferred depth.
            step=max(1,round(w/160))
            r,c=np.nonzero(lum[::step,::step]>.001)
            r=r*step;c=c*step
            right=np.cross([0,0,1],axis)
            coords=(np.array(center)+scale*((lum[r,c,None]-.5)*np.array(axis)
                    +((c[:,None]+.5)/w-.5)*right+(.5-(r[:,None]+.5)/H)*np.array([0,0,1])))
            if j==0:
                points=b.data.collections.new('Depth samples - inspection only')
                guides.children.link(points)
                points.hide_viewport=True;points.hide_render=True
            m=b.data.meshes.new(name+' depth samples')
            m.from_pydata(coords.tolist(),[],[]);m.update()
            cloud=b.data.objects.new(name+' surface',m);points.objects.link(cloud)
            cloud.hide_render=True;cloud.hide_select=True
    del raw
for screen in b.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            v=area.spaces.active.region_3d
            v.view_perspective='ORTHO'
            v.view_rotation=Vector((0,1,0)).to_track_quat('-Z','Y')
            v.view_location=center;v.view_distance=scale*1.34
s['Reference notes']='Ink is the geometry target. Toggle Expected to review the source. Toggle one collection at a time. Front / Right / Back. Depth samples are checks, never export.'
report['layout']='Front / Right side facing left / Back. Manually verify landmarks, identity and occlusion.'
s['Source summary']=json.dumps(report,ensure_ascii=False)
b.context.preferences.filepaths.file_preview_type='NONE'
b.context.preferences.filepaths.save_version=0
b.ops.wm.save_as_mainfile(filepath=str(out/'Guides.blend'),compress=True)
(out/'guide-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
print('GUIDES OK',report)
