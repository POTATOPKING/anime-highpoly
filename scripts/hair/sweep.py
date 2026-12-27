"""Editable sweeps in Blender. Import build() or run on a copy of a character."""
import bpy as b
import numpy as np
from pathlib import Path
import sys, json
from mathutils import Vector
def unit(a):
    n=np.linalg.norm(a,axis=-1,keepdims=True)
    if n.min()<1.e-8:raise ValueError('degenerate frame or station')
    return a/n
def frame(L):
    c=np.array(L['center'],float);w=np.array(L['width']);h=np.array(L['thickness'])
    y=np.radians(L['yaw'])
    if c.shape!=(len(y),3) or len(y)<5 or min(w.min(),h.min())<=0 or not np.isfinite(np.c_[c,w,h,y]).all():raise ValueError(L['id'])
    T=unit(np.gradient(c,axis=0));axis=np.c_[np.sin(y),-np.cos(y),np.zeros_like(y)]
    U=unit(np.cross(axis,T));V=unit(np.cross(T,U))
    if (np.sum(U[1:]*U[:-1],axis=1)<0).any():raise ValueError('yaw discontinuity '+L['id'])
    return c,T,U,V,w,h
def grid(M,N,offset):
    i=(np.arange(M-1)*N)[:,None]+np.arange(N)+offset
    j=i+1;j[:,-1]-=N
    return np.stack((i,j,j+N,i+N),axis=-1).reshape((-1,4))
def geo(L,paint):
    c,T,U,V,w,h=frame(L);m=len(c)
    rng=np.random.default_rng(L['seed']);phase=rng.uniform(0,6.28);res=L.get('detail',1)
    n=[48,104,160][res];t=np.linspace(0,1,m)[:,None];a=2*np.pi*np.arange(n)[None]/n
    # Drifting channels and fine ridges. Filaments use the very same displaced profile.
    def surface(a,t):
        wave=a+.071*np.sin(t*5+phase)+.048*np.sin(a*3+2*t+phase)
        amp=np.sin(t*np.pi)**.75
        valley=(.5+.5*np.sin(wave*16+phase*3+t))**7
        micro=(.5+.5*np.sin(wave*31+phase+t*3))**4
        crest=np.cos(6*wave+phase)
        g=1+amp*(.047*crest+.026*np.sin(9*wave-t*3)-.068*valley-.025*micro+.008*np.cos(42*a+phase+t*7))
        return np.cos(a),np.sin(a)*g,1+amp*(.027*crest-.093*valley-.041*micro+.025*np.sin(9*wave+phase))
    i=np.arange(m)
    A,B,G=surface(a,t)
    centers=[np.repeat(i,n)];hori=[(A*w[:,None]).ravel()];vert=[(B*h[:,None]).ravel()]
    tone=[G.ravel()];faces=[grid(m,n,0)]
    caps=[list(range(n-1,-1,-1)),list(range((m-1)*n,m*n))]
    start=m*n
    strands=0
    for j in range([0,7,13][res]):
        angle=rng.uniform(.35,2.76);drift=rng.uniform(-.24,.24)
        for layer in range(1+int(rng.random()<.65)):
            lo=rng.integers(4,21);hi=rng.integers(42,m-1) if m>=54 else m-1
            if hi-lo<5 or w.max()<.025:continue
            ix=i[lo:hi];u=t[ix];r=np.linspace(0,1,len(ix))[:,None]
            ang=angle+drift*r+.065*np.sin(u*6+phase+j)+layer*.037
            aa,bb,_=surface(ang,u)
            rho=np.minimum(w[ix],h[ix])[:,None]
            radius=np.minimum(rng.uniform(.00145,.0043)*np.sin(r*np.pi)**.75+.00008,rho*.12)
            th=np.arange(6)[None]*np.pi/3
            x=w[ix,None]*aa+radius*(np.cos(th)+aa*.45)
            z=h[ix,None]*bb+radius*(np.sin(th)+bb*.45)
            centers.append(np.repeat(ix,6));hori.append(x.ravel());vert.append(z.ravel())
            tone.append(np.full(x.size,rng.choice([.86,.94,1.13,1.19,1.24])))
            faces.append(grid(len(ix),6,start));caps.extend((list(range(start+5,start-1,-1)),list(range(start+x.size-6,start+x.size))))
            start+=x.size;strands+=1
    ids=np.concatenate(centers);u=t[ids];A=np.concatenate(hori)[:,None]*U[ids];B=np.concatenate(vert)[:,None]*V[ids]
    P=c[ids]+A+B;ink=np.concatenate(tone)[:,None];colors=paint(L,P,u,ink)
    return P,np.concatenate(faces).tolist()+caps,colors,(ids,u,A,B,U,V,T),strands,n
def controls(obj,P,params,settings):
    ids,u,A,B,U,V,T=params
    MM=float(b.context.scene.unit_settings.scale_length)*1000
    obj.shape_key_add(name='Basis',from_mix=False)
    def add(key,d,amount,desc):
        k=obj.shape_key_add(name=key,from_mix=False);k.slider_min=-1;k.slider_max=1
        k.data.foreach_set('co',np.ascontiguousarray(P+d,dtype='f').ravel())
        v=float(settings.get(key,0))
        if not -amount<=v<=amount:raise ValueError('out of range '+key)
        obj[key]=v;obj.id_properties_ui(key).update(default=0.,min=-float(amount),max=float(amount),precision=2,description=desc)
        dr=k.driver_add('value').driver;dr.type='SCRIPTED';dr.expression='x/'+str(float(amount))
        x=dr.variables.new();x.name='x';x.type='SINGLE_PROP';x.targets[0].id=obj;x.targets[0].data_path='["'+key+'"]'
    s=u*u*(3-2*u);mid=np.sin(u*np.pi)**2
    for j,(region,influence,amount) in enumerate([('发尖',s,16),('中段',mid,10),('发根',(1-u)**4,5)]):
        for k,(label,axis) in enumerate([('左右',[1,0,0]),('前后',[0,-1,0]),('升降',[0,0,1])]):
            add('%02d %s%s'%(j*3+k+1,region,label),influence*axis*amount/MM,amount,'单位 mm，正值朝正视图右侧、镜头或上方')
    add('10 束宽',A*.45,45,'横截面半宽变化百分比')
    add('11 厚度',B*.4,40,'半厚度变化百分比')
    add('12 扭转',np.cross(T[ids],A+B)*np.tan(np.radians(22))*s,22,'沿发流渐进旋转，单位为近似度数')
    add('13 卷曲',np.sin(2*np.pi*u)*np.sin(np.pi*u)*V[ids]*8/MM,8,'法向 S 弯幅度 mm')
    add('14 收尖',-(A+B)*s*.65,65,'末段收细百分比')
    if set(settings)-set(obj.keys()):raise ValueError('unrecognized setting')
def default_paint(L,P,u,ink):
    return (np.array([.65,.37,.18])+u*[-.2,-.15,-.04])*ink
def standard_mat():
    m=b.data.materials.new('Flow | bronze');m.use_nodes=True
    tree=m.node_tree;vc=tree.nodes.new('ShaderNodeVertexColor');vc.layer_name='Flow'
    tree.links.new(vc.outputs['Color'],tree.nodes['Principled BSDF'].inputs['Base Color'])
    return m
def child(parent,name):
    c=b.data.collections.new(name);parent.children.link(c);return c
def build(sweeps,mat=None,paint=default_paint,attribute='Flow',hairmesh=None):
    """Return a list of mesh objects and paired rails. Source coordinates in scene units."""
    root=child(b.context.scene.collection,'00 FLOW | 原画发束');groups={};out=[];rails=[]
    mat=mat or standard_mat()
    for L in sweeps['locks']:
        name=L['id'];key=L['group']
        if key not in groups:groups[key]=child(root,key)
        c,T,U,V,w,h=frame(L)
        P,F,C,params,count,n=geo(L,paint)
        if not np.isfinite(P).all() or C.shape!=P.shape:raise ValueError(name)
        m=b.data.meshes.new('Sweep | '+name);m.from_pydata(P.tolist(),[],F);m.update()
        if m.validate():raise ValueError(name+' topology')
        m.polygons.foreach_set('use_smooth',np.ones(len(m.polygons),bool))
        v=m.color_attributes.new(name=attribute,type='FLOAT_COLOR',domain='POINT')
        v.data.foreach_set('color',np.c_[C,np.ones(len(C))].astype('f').ravel())
        o=b.data.objects.new('Flow '+name,m);groups[key].objects.link(o);o.data.materials.append(mat)
        controls(o,P,params,L.get('settings',{}))
        m['sections']=len(c);m['ring']=n;m['filaments']=count;m['observed']=' '.join(L.get('references',[]))
        out.append(o)
        idx=np.unique(np.r_[np.arange(0,len(c),4),len(c)-1])
        rails.append((name,(c-U*w[:,None])[idx].tolist(),(c+U*w[:,None])[idx].tolist()))
    if hairmesh:
        sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
        import hair_guides
        # HairMesh wall previews are optional. The full-resolution sweep uses the same section rails.
        walls=hair_guides.hairwalls(rails,hairmesh,step=.045)
        if len(walls)!=len(out):raise RuntimeError('wall count')
    return out,rails
if __name__=='__main__':
    data,dst,*arg=map(Path,sys.argv[sys.argv.index('--')+1:])
    if not b.app.background or dst.exists() or any(i.exists() for i in arg):raise ValueError('background and new destinations required')
    data=json.loads(data.read_text(encoding='utf8'))
    out,_=build(data,hairmesh=arg[0] if arg else None)
    b.ops.wm.save_as_mainfile(filepath=str(dst.resolve()),compress=True)
