"""Rebase an unmodified Linen master onto another canonical head. Blender 5.3."""
from pathlib import Path
import sys, json, hashlib, argparse, re
import numpy as np
import bpy as b
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent))
from bridge import coords, data, pose
ASSETS=Path(__file__).resolve().parents[2]/'assets'/'head'
FAMILY=ASSETS/'family'
SOURCE=ASSETS/'HeadMaster.blend'
BASE_HASH='5add6830aadfe49e486656deb89a87162b1d520b5632e4542c02b7a187803f42'
def soft(x):
    q=np.clip(x,0.,1.)
    return q*q*(3.-2.*q)
def ga(x,s):return np.exp(-(x/s)**2)
def as_array(m):return np.array(m,dtype=np.float64)
def point(p,m):return p@m[:3,:3].T+m[:3,3]
def put(arr,p):
    if not np.isfinite(p).all():raise ValueError('Nonfinite vertex')
    arr.foreach_set('co',np.ascontiguousarray(p,dtype=np.float32).ravel())
def globe(x,h):
    a=x-86;z=h-438+.17*a
    return -208.95+.408*a+.00524*a*a+.000015*a**3+.0084*z*z
def ocular(u,h,q):
    d=u-87;z=h-(439.-.22*d)
    return q['tilt']*d*ga(h-434,117)+q['opening']*z*ga(z,62)+q['arch']*ga(d,34)*ga(h-439,65)
def warp(P,o,q):
    # Uniform deformation of all layers, including hidden sclera, return edges, and all shape targets.
    x=P[:,0]*100.;h=362.-100.*P[:,2];y=P[:,1]*100.
    u=abs(x);sg=np.sign(x);nm=o.name.rsplit('.',1)[0]
    if o.name.startswith('Auricle'):
        # Re-seat the pinna on the temple. Turn its front edge into the skull.
        a=np.radians(22)
        U=169+.92*((u-211)*np.cos(a)+(y-19)*np.sin(a))-.155*(h-471)
        y=7+.92*(-(u-211)*np.sin(a)+(y-19)*np.cos(a))
        h=470+(h-471)*.88
        u=U;x=sg*u
    elif o.name.startswith('Ear root'):
        u=u-22.-.12*(h-470);x=sg*u;h=470+.80*(h-470)
    if nm in ('Jade iris','Pupil','Caustic') or nm.startswith('Catchlight'):
        du=q['irisX'];dv=q['irisZ']
        if nm=='Pupil':du*=q['pupil'];dv*=q['pupil']
        U=(u-85.8)*du+85.8; H=(h-434.7)*dv+434.7
        # Solve the inverse lid shear on the front shell to keep iris and catchlights round.
        target=(h-434.7)*du*(1.+q['eyeWidth']*.75+q['temple']*.6)*dv+434.7+ocular(85.8,434.7,q)
        for _ in range(5):
            res=H+ocular(U,H,q)-target
            jac=1.+(ocular(U,H+.02,q)-ocular(U,H-.02,q))/.04
            H-=res/np.maximum(.42,jac)
        y=y+globe(U,H)-globe(u,h)
        h=H;u=U;x=u*sg
    # Smooth lower-face proportions start below the eyes. Use the same mapping on the neck.
    face=soft((-y-58)/74)
    front=soft((-y+20)/95)
    low=soft((h-353)/312)*1.035
    neck=soft((715-h)/90)
    # A partition of unity gives a continuous temple to jaw transition.
    mid=.5*(1+np.tanh((h-421)/47))
    base=.5*(1+np.tanh((h-523)/49))
    end=.5*(1+np.tanh((h-598)/31))
    width=(q['skull']*soft((401-h)/180)+q['temple']*soft((h-180)/160)*(1-mid)
           +q['cheek']*mid*(1-base)+q['jaw']*base*(1-end)*front+q['chin']*end*front)
    DX=x*width
    DY=-q['forward']*ga(h-614,49)*ga(u,86)*front-q['fullness']*ga(u-100,53)*ga(h-505,78)*face
    DH=q['lower']*low*(.64+.36*front)*neck+q['eyeLevel']*ga(h-427,143)
    # Nose, philtrum and vermilion. Mouth line follows the skin.
    nose=ga(u,29)*ga(h-515,40)*soft((-y-200)/41)
    DX+=q['noseWidth']*x*nose+q['lipWidth']*x*ga(h-564,28)*ga(u,60)*face
    DH+=q['lipCurve']*ga(h-566,22)*ga(u-36,20)*face
    DY-=q['nose']*(.61*nose+.39*ga(u,25)*ga(h-482,71)*face)
    # Independent eye axis, width and lid arc. Preserve nearby mesh continuously at the orbit.
    d=u-87;z=h-(439-.22*d)
    region=soft((u-5)/31)*soft((184-u)/34)*soft((h-316)/62)*soft((510-h)/43)*soft((-y-64)/62)
    DX+=sg*(q['gap']+q['eyeWidth']*d)*region
    DH+=ocular(u,h,q)*soft((u+3)/42)*soft((216-u)/74)*soft((-y+5)/125)
    if nm=='Brow':
        lift=(q['brow']+(q['browTilt']-q['tilt'])*(u-83)+q['browArch']*ga(u-94,32))
        if len(P)==1833 and np.ptp(u[:13])<4:
            local=h-h.reshape(-1,13).mean(axis=1).repeat(13)
            DH+=(q['browWeight']-1)*local
        DH+=lift
        DY+=.10*lift
    return np.stack([.01*(x+DX),.01*(y+DY),.01*(362.-h-DH)],axis=1)

def preserve_margin(mesh,p,target):
    # Project just the excessively rotated faces back towards their original oriented area.
    # Use all contact vertices for the correction. Interior folds are not removed by shading.
    faces=np.empty((len(mesh.loop_triangles),3),'i')
    mesh.loop_triangles.foreach_get('vertices',faces.ravel())
    partial=faces[(np.abs(target-p).sum(1)[faces]>1.e-10).any(1)]
    src=p[partial];normal=np.cross(src[:,1]-src[:,0],src[:,2]-src[:,0])
    weights=np.linalg.norm(normal,axis=1)
    normal/=np.maximum(weights,1.e-15)[:,None]
    # Most triangles are well conditioned and do not need correction.
    test=target[partial]
    val=(np.cross(test[:,1]-test[:,0],test[:,2]-test[:,0])*normal).sum(1)
    low=partial[val<weights*.12]
    if not len(low):return target
    roi=np.isin(partial,np.unique(low)).any(1)
    for _ in range(3):roi=np.isin(partial,np.unique(partial[roi])).any(1)
    f=partial[roi];n=normal[roi];w=weights[roi]
    for _ in range(420):
        t=target[f];e=t[:,1]-t[:,0];v=t[:,2]-t[:,0]
        bad=.10*w-(np.cross(e,v)*n).sum(1)
        idx=bad>0
        if not idx.any():break
        g1=np.cross(v[idx],n[idx]);g2=np.cross(n[idx],e[idx])
        G=np.stack([-g1-g2,g1,g2],1)
        corr=(bad[idx]*.55/np.maximum((G*G).sum((1,2)),1e-16))[:,None,None]*G
        np.add.at(target,f[idx],corr)
    return target

def augment(o,ctrl,added):
    if not o.data.shape_keys:return
    hobj=o.name.startswith('Head •')
    p=coords(o.data.vertices).astype(float)
    x,y,h=p[:,0]*100,p[:,1]*100,362-p[:,2]*100
    u=abs(x);face=soft((-y-72)/70)
    def add(k,dx=0,dh=0,expr=None):
        kb=o.shape_key_add(name=added[k],from_mix=False)
        kb.slider_min=-1;kb.slider_max=1
        target=p.copy();target[:,0]+=dx*.01;target[:,2]-=dh*.01
        put(kb.data,target)
        dr=kb.driver_add('value').driver;dr.type='SCRIPTED' if expr else 'AVERAGE'
        for name,prop in [('a',added[k])]+([('t',names['blink'])] if expr else []):
            v=dr.variables.new();v.name=name;v.type='SINGLE_PROP';v.targets[0].id=ctrl;v.targets[0].data_path='["'+prop+'"]'
        if expr:dr.expression=expr
    if hobj:
        add('zygoma',dx=.051*x*ga(h-486,40)*soft((h-441)/32)*soft((-y+14)/84))
    if hobj or o.name.startswith('Cupid '):
        add('midface',dh=8.5*soft((h-470)/80)*soft((677-h)/52))
    if o.name.startswith('Brow.'):
        add('browArch',dh=-5.2*ga(u-100,34))
    if hobj or (not o.name.startswith(('Cupid ','Brow.'))):
        mask=soft((u-8)/27)*soft((188-u)/36)*soft((h-342)/47)*soft((525-h)/55)*soft((-y-67)/63)
        add('openness',dh=5.6*np.tanh((h-eyeCenter+.145*(u-86))/26)*mask,expr='a*(1-t)')

def fit_brows(s,head,ctrl):
    """Project editable brow strips onto the deformed skin and refit their depth drivers."""
    brows=[s.objects['Brow.'+suffix] for suffix in ('L','R')]
    def project(p,skin):
        a=p.copy()
        for i,(x,_,z) in enumerate(a):
            hit,q,_,_=skin.ray_cast((float(x),-5.,float(z)),(0.,1.,0.))
            if not hit:raise ValueError('brow missed forehead')
            a[i,1]=q.y-.012
        return a
    rest={};depths={}
    for o in brows:
        rest[o.name]=coords(o.data.vertices).astype(float)
    for key in ['base','blink','brow','browArch','slope','spacing','angle','wide','openness']:
        if key!='base' and key not in names:continue
        pose(s,head,{} if key=='base' else {key:1.})
        dg=b.context.evaluated_depsgraph_get()
        skin=head.evaluated_get(dg)
        for o in brows:
            a=rest[o.name]
            kb=o.data.shape_keys.key_blocks
            src=coords(kb[names[key]].data).astype(float) if key!='base' and names[key] in kb else a
            depths[o.name,key]=project(src,skin)
    pose(s,head,{})
    for o in brows:
        m=o.data;kb=m.shape_keys.key_blocks
        put(m.vertices,depths[o.name,'base'])
        put(kb[0].data,depths[o.name,'base'])
        for key in ['blink','brow','browArch','slope','spacing','angle','wide','openness']:
            if key not in names:continue
            if names[key] not in kb:
                k=o.shape_key_add(name=names[key],from_mix=False)
                k.slider_min=0 if key=='blink' else -1;k.slider_max=1
                dr=k.driver_add('value').driver;dr.type='AVERAGE'
                v=dr.variables.new();v.name='a';v.type='SINGLE_PROP'
                v.targets[0].id=ctrl;v.targets[0].data_path='["'+names[key]+'"]'
            put(kb[names[key]].data,depths[o.name,key])
        # Lowered eyebrows move over the supraorbital ridge, most noticeably on close.
        fix=o.shape_key_add(name='眉弓 • 下压补偿',from_mix=False)
        pt=coords(m.vertices).astype(float)
        pt[:,1]-=.019
        put(fix.data,pt)
        dr=fix.driver_add('value').driver;dr.type='SCRIPTED';dr.expression='max(0,-a)*(.78+.22*t)'
        for prop,var in [('brow','a'),('blink','t')]:
            v=dr.variables.new();v.name=var;v.type='SINGLE_PROP'
            v.targets[0].id=ctrl;v.targets[0].data_path='["'+names[prop]+'"]'
        m.update()
    pose(s,head,{})

def relink(s):
    # Barycentric locations persist under an unchanged topology. Recompute rest offsets, then
    # reattach each 35-vertex lash row for every driven key shared with its upper/lower band.
    anchors=json.loads(s['attachment_map'])
    cache={};edits={}
    def get(n,key):
        if (n,key) not in cache:cache[n,key]=coords(s.objects[n].data.shape_keys.key_blocks[key].data).astype(float)
        return cache[n,key]
    for rec in anchors:
        ob,i,band,tri,weights,_=rec
        w=np.asarray(weights);root=get(ob,0)
        rec[5]=(root[i]-w@get(band,0)[tri]).tolist()
        for key in s.objects[ob].data.shape_keys.key_blocks.keys()[1:]:
            if key not in s.objects[band].data.shape_keys.key_blocks:continue
            dest=get(ob,key);v=w@(get(band,key)[tri]-get(band,0)[tri])
            dest[i:i+35]+=v-(dest[i]-root[i])
            edits[ob,key]=dest
    for (ob,key),new in edits.items():put(s.objects[ob].data.shape_keys.key_blocks[key].data,new)
    s['attachment_map']=json.dumps(anchors)

def load(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def generate(record,dest,extra):
    global names,eyeCenter
    if dest.exists() or dest.suffix!='.blend':raise ValueError('use a new .blend output')
    b.ops.wm.open_mainfile(filepath=str(SOURCE),use_scripts=False,load_ui=False)
    s=b.context.scene
    head=next(o for o in s.objects if o.name.startswith('Head •'))
    ctrl,names=data(s,head);pose(s,head,{})
    q=record['shape']
    assert len(names)==18 and len(head.data.vertices)==307936
    eyeCenter=438.+q['eyeLevel']+q['arch']
    for o in list(s.objects):
        if o.type!='MESH':continue
        m=o.data;T=as_array(o.matrix_world);inv=np.linalg.inv(T)
        def convert(arr):return point(warp(point(coords(arr).astype(float),T),o,q),inv)
        if m.shape_keys:
            for i,key in enumerate(m.shape_keys.key_blocks):
                updated=convert(key.data)
                if i==0:
                    rest=updated
                    put(m.vertices,updated)
                elif o==head and key.name==names['blink']:
                    updated=preserve_margin(m,rest,updated)
                put(key.data,updated)
        else:put(m.vertices,convert(m.vertices))
        m.update()
    if extra:
        added={}
        for k,title,desc in [('zygoma','颧颊宽','加宽眼下外轮廓'),('midface','面中长度','鼻下和唇线向下'),('browArch','眉峰弧度','抬高眉峰'),('openness','眼裂高度','睁眼幅度，闭合时渐退')]:
            prop=f'{len(names)+1:02} {title}';names[k]=added[k]=prop;ctrl[prop]=0.
            ctrl.id_properties_ui(prop).update(min=-1.,max=1.,default=0.,description=desc,precision=3)
        s['head_params']=json.dumps(names,ensure_ascii=False)
        for o in list(s.objects):
            if o.type=='MESH':augment(o,ctrl,added)
    fit_brows(s,head,ctrl)
    relink(s)
    s['head_family']=json.dumps(record,ensure_ascii=False)
    s['head_version']='AHP Family 2.0 / '+record['id'];ctrl['source_id']=record['id']
    s['notes']=record['label']+' · '+record['eye']
    t=next(t for t in b.data.texts if t.name.startswith('使用说明'))
    t.clear();t.write(s['notes']+'\n'+record['desc']+'\n选中 00_HEAD，展开对象属性 → 自定义属性。参数归零恢复本套母版。18 为闭眼（0 到 1），其余为 −1 到 1。先调结构再调眼神，检查多个角度。\n'+json.dumps(names,indent=2,ensure_ascii=False))
    pose(s,head,{})
    b.context.view_layer.update()
    b.context.preferences.filepaths.save_version=0
    b.ops.wm.save_as_mainfile(filepath=str(dest.resolve()),compress=True,relative_remap=True)
    print('BUILT',dest.name,len(names),flush=True)
if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('profile',help='profile id, all, or a custom JSON record')
    arg.add_argument('output',type=Path,help='a new .blend, or a directory for all')
    arg.add_argument('--original-controls',action='store_true')
    opt=arg.parse_args(sys.argv[sys.argv.index('--')+1:])
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest()!=BASE_HASH:raise ValueError('need unmodified HeadMaster.blend')
    lib=load(FAMILY/'profiles.json')
    if opt.profile=='all':
        opt.output.mkdir(exist_ok=True,parents=True)
        for item in lib:
            if not re.fullmatch('[A-Za-z0-9_]+',item['id']):raise ValueError('unsafe name')
            if (opt.output/(item['id']+'.blend')).exists():raise FileExistsError(item['id'])
        for item in lib:generate(item,opt.output/(item['id']+'.blend'),not opt.original_controls)
    else:
        row=next((r for r in lib if r['id']==opt.profile),None)
        if row is None:
            row=load(opt.profile)
            if set(row['shape'])!=set(lib[0]['shape']) or not np.isfinite(list(row['shape'].values())).all():raise ValueError('profile schema')
        generate(row,opt.output,not opt.original_controls)
