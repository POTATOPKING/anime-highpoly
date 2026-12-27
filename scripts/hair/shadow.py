"""Blender. Local shadow treatment using a per-vertex weight, with visible, editable nodes."""
import bpy as b
import numpy as np
def apply(material,objects,weight_fn,amount=.26,relief=.45,tint=(1,.80,.78),attribute='NapeLight',pigment='Linen'):
    """Requires a Principled surface with linked base & emission colors, constant emission strength.
    Pass a dedicated hair material and an explicit list of its single-user mesh objects.
    The weight callback takes (object, world XYZ matrix), returning [0,1] point weights.
    """
    if not (0<=amount and 0<=relief<=1):raise ValueError('invalid shade limits')
    tree=material.node_tree
    if not tree or tree.nodes.get('Nape | Mask'):raise ValueError('expected untreated material')
    shader=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    strength=shader.inputs['Emission Strength']
    base=shader.inputs['Base Color'];em=shader.inputs['Emission Color']
    if strength.is_linked or not (base.is_linked and em.is_linked):raise ValueError('check color sources')
    raw=next(n for n in tree.nodes if n.type=='VERTEX_COLOR' and n.layer_name==pigment)
    work=[]
    for ob in objects:
        if ob.type!='MESH' or ob.active_material!=material or ob.data.users!=1 or ob.data.attributes.get(attribute):
            raise ValueError('check mesh and material scope '+ob.name)
        p=np.empty((len(ob.data.vertices),3),'f');ob.data.vertices.foreach_get('co',p.ravel())
        A=np.array(ob.matrix_world);world=p@A[:3,:3].T+A[:3,3]
        w=np.asarray(weight_fn(ob,world),dtype='f')
        if w.shape!=(len(p),) or not np.isfinite(w).all():raise ValueError('bad mask')
        work.append((ob,np.clip(w,0,1)))
    if not work:raise ValueError('no target meshes')
    for ob,w in work:
        a=ob.data.attributes.new(name=attribute,type='FLOAT',domain='POINT')
        a.data.foreach_set('value',w.ravel());ob.data.update()
    link=tree.links.new
    def node(kind,label,x,y):
        n=tree.nodes.new('ShaderNode'+kind);n.name='Nape | '+label;n.label=n.name;n.location=(x,y);return n
    ox,oy=shader.location
    mask=node('Attribute','Mask',ox-1040,oy-570);mask.attribute_name=attribute
    fade=node('Math','AO relief',ox-830,oy-520);fade.operation='MULTIPLY';fade.inputs[1].default_value=relief
    link(mask.outputs['Fac'],fade.inputs[0])
    lit=node('MixRGB','Pigment',ox-530,oy-465)
    link(fade.outputs[0],lit.inputs[0]);link(base.links[0].from_socket,lit.inputs[1]);link(raw.outputs['Color'],lit.inputs[2])
    link(lit.outputs[0],base)
    wrap=node('MixRGB','Warm bounce',ox-725,oy-765);wrap.blend_type='MULTIPLY'
    link(mask.outputs['Fac'],wrap.inputs[0]);link(lit.outputs[0],wrap.inputs[1]);wrap.inputs[2].default_value=(*tint,1)
    link(wrap.outputs[0],em)
    gain=node('Math','Local fill',ox-300,oy-685);gain.operation='MULTIPLY_ADD';gain.inputs[1].default_value=amount;gain.inputs[2].default_value=strength.default_value
    link(mask.outputs['Fac'],gain.inputs[0]);link(gain.outputs[0],strength)
    return dict(objects=len(work),mask=attribute,affected=sum(int(np.count_nonzero(w>.01)) for _,w in work),relief=relief,amount=amount,tint=tint)
