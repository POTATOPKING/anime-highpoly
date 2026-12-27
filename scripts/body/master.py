"""Neutral, opaque dress form in canonical space. Run in Blender 5.3 in a clean background session."""
import bpy as b, numpy as np, sys, math,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent));sys.dont_write_bytecode=True
from controls import empty, apply, coordinates, B, G

def mannequin(coll,step=.013):
    verts=[];faces=[]
    def loft(values,side=1,num=64,mode=''):
        v=np.array(values,dtype=float)
        # shape-preserving slopes around close stations
        heights=v[:,0];dk=np.diff(v[:,1:],axis=0)/np.diff(heights)[:,None]
        slope=np.vstack([dk[0],np.where(dk[1:]*dk[:-1]>0,2*dk[1:]*dk[:-1]/np.where(abs(dk[1:]+dk[:-1])>1e-8,dk[1:]+dk[:-1],1),0),dk[-1]])
        off=len(verts)
        hh=np.linspace(heights[0],heights[-1],max(32,int((heights[-1]-heights[0])*1.2)))
        a=np.linspace(0,2*np.pi,num,endpoint=False);S=np.sin(a);C=np.cos(a)
        for i,h in enumerate(hh):
            j=min(len(heights)-2,max(0,np.searchsorted(heights,h)-1))
            span=heights[j+1]-heights[j];u=(h-heights[j])/span
            x,y,w,d=(1-u*u*(3-2*u))*v[j,1:]+u*u*(3-2*u)*v[j+1,1:]+span*u*(1-u)*((1-u)*slope[j]-u*slope[j+1])
            xx=x+w*S;yy=y-d*C;zz=(841-h)*np.ones_like(a)
            if mode=='leg':
                xx+=S*(1.8*G(h-647+17*S,31)+1.05*G(h-772-4*S,6)*G(abs(S)-1,.2))
                yy-=C*(1.75*G(h-586,9)*G(S,.43)+.85*G(h-651,57)*G(S-.12,.21))*np.clip(C*4,0,1)
            if mode=='trunk':
                yy+=2.05*G(h-295,35)*G(S,.26)*np.clip(C,0,1)
                yy+=1.6*G(h-340,18)*np.clip(-C,0,1)
            verts.extend(np.stack([xx*side,yy,zz],axis=-1)*.01)
            if i:
                l=off+(i-1)*num
                for k in range(num):
                    q=l+k;r=l+(k+1)%num
                    faces.append([q,q+num,r+num,r] if side>0 else [q,r,r+num,q+num])
        end=off+(len(hh)-1)*num
        f0=list(range(off,off+num));f1=list(range(end,end+num))[::-1]
        faces.extend([f0[::side],f1[::side]])
    loft([(205,0,1,13.1,13.2),(224,0,0,13.6,14.1),(230,0,0,19,15.2),(236,0,0,38,18.1),(243,0,-.5,49,23),(256,0,-2,49,26),(268,0,-5,44,31.6),(285,0,-9.7,43.5,36.3),(301,0,-8.9,39.8,33.2),(316,0,-5.1,35.6,28.4),(339,0,-2.5,32.5,26.3),(356,0,-2,37.9,29.8),(380,0,.5,53,36),(402,0,1.4,62,40),(411,0,1.4,62.5,40.5),(428,0,1,56,35),(441,0,0,33.3,21.5),(444,0,0,16,12)],num=92,mode='trunk')
    for s in (-1,1):
        loft([(385,29,2,18,23),(406,33,1,27.9,35),(428,34,1.2,31.5,39.6),(449,35.3,1,32.5,41.2),(475,36,.4,32.6,42.5),(497,35,-1.2,30.5,41.1),(530,32.8,-4,25.1,35.8),(561,30.7,-7,20.7,28),(583,30.2,-8,19.2,22.3),(598,31.3,-6.2,18.6,21.3),(613,33.6,-.2,18.1,20.9),(640,38,9.4,19.4,25.1),(662,39.1,12.6,19.2,25),(697,38.5,11.3,16.2,21.4),(729,37,10,12.1,16.7),(760,36.5,7.5,10.2,13.8),(778,36,5.5,10.6,14.4),(796,35.4,-1.2,12.1,18.8),(807,35.4,-12,13.2,27.1),(818,35.4,-24,14.3,27.8),(828,35.4,-41,14.6,18.2),(834,35.4,-43.5,13,13.4),(836,35.4,-43.5,10,11)],s,mode='leg')
        loft([(235,48,0,4,6),(241,50,1,12.1,15.3),(254,53.7,2.5,14.6,18.5),(269,59,4,13.3,16),(290,62.6,5,11.8,14.6),(310,66,6,10.8,12.5),(321,70,6.5,10.6,11.8),(341,78,5,11.7,13),(355,84.4,4,11.3,12.9),(378,95,2,10.4,11.7),(410,112,0,7.65,9),(430,120,-1.2,7,8.3),(434,121,-2,5,6)],s,48)
        loft([(413,114,0,6.3,8.2),(429,121,-1,8.5,8.8),(445,127,-3,12,8.9),(457,131,-4,11.8,7),(461,132,-4,7,5)],s,40)
        for j,dh in enumerate([21,26,25,19]):
            x=121.8+5.93*j
            loft([(450,x,-4,2.75,4.2),(458,x+1.8,-5,2.62,3),(456+dh*.65,x+5,-4+j*.4,2.34,2.5),(456+dh,x+6,-2.5+j*.4,1.79,2),(458+dh,x+6,-2.2,1,1)],s,20)
        loft([(434,120,-4,5,5),(448,115,-8,4.8,4.5),(460,115,-8,3.2,3.5),(466,116.5,-7,1.4,1.6)],s,20)
    mesh=b.data.meshes.new('AT | Unitard surface');mesh.from_pydata(verts,[],faces);mesh.update()
    ob=b.data.objects.new('AT | Form · Linen',mesh);coll.objects.link(ob)
    b.ops.object.select_all(action='DESELECT');ob.select_set(True);b.context.view_layer.objects.active=ob
    mesh.remesh_voxel_size=step;mesh.use_remesh_preserve_volume=True
    b.ops.object.voxel_remesh()
    mod=ob.modifiers.new('Profile smoothing','SMOOTH');mod.factor=.81;mod.iterations=7
    b.ops.object.modifier_apply(modifier=mod.name)
    mesh=ob.data;mesh.polygons.foreach_set('use_smooth',[True]*len(mesh.polygons))
    m=b.data.materials.new('AT | mineral blue stretch');m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.119,.266,.314,1);bs.inputs['Roughness'].default_value=.63
    m.diffuse_color=(.119,.266,.314,1);mesh.materials.append(m)
    return ob
if __name__=='__main__':
    dst=Path(sys.argv[sys.argv.index('--')+1]).resolve()
    if dst.exists():raise FileExistsError(dst)
    b.ops.wm.read_factory_settings(use_empty=True);s=b.context.scene;s.unit_settings.scale_length=.23
    col=b.data.collections.new('AT • Body master');s.collection.children.link(col)
    ob=mannequin(col,.0145);ctrl=empty(col,B)
    b.context.view_layer.update()
    apply(ob,ctrl,'form',coordinates(ob))
    b.ops.object.select_all(action='DESELECT');ctrl.select_set(True);b.context.view_layer.objects.active=ctrl
    import bmesh
    bm=bmesh.new();bm.from_mesh(ob.data);nm=sum(not e.is_manifold for e in bm.edges)
    print(len(ob.data.vertices),len(ob.data.polygons),'nonmanifold',nm, 'keys',len(ob.data.shape_keys.key_blocks))
    assert nm==0 and len(ob.data.shape_keys.key_blocks)==len(B)+1
    bm.free()
    for area in b.context.screen.areas:
        if area.type=='PROPERTIES':area.spaces.active.context='OBJECT'
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_location=(0,0,3.3)
            area.spaces.active.region_3d.view_distance=10
            area.spaces.active.shading.color_type='MATERIAL'
    b.ops.wm.save_as_mainfile(filepath=str(dst),compress=True)
