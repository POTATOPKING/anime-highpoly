"""Blender. Tune an existing Principled material in place on a working copy."""
def tune(mat,rough,sheen,gain=1.,spec=.26,bump=.08):
    if not mat.node_tree:raise ValueError(mat.name)
    if not all(0<=v<=1 for v in (rough,sheen,spec,bump)):raise ValueError('material bounds')
    tree=mat.node_tree;bs=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    old={}
    for k,v in [('Roughness',rough),('Sheen Weight',sheen),('Specular IOR Level',spec)]:
        socket=bs.inputs[k];old[k]=socket.default_value
        if socket.is_linked:
            remap=tree.nodes.new('ShaderNodeMath');remap.operation='MULTIPLY_ADD'
            remap.location=(bs.location.x-210,bs.location.y-360);remap.label='AT | '+k
            remap.inputs[1].default_value=.22;remap.inputs[2].default_value=.78*v
            tree.links.new(socket.links[0].from_socket,remap.inputs[0])
            tree.links.new(remap.outputs[0],socket)
        socket.default_value=v
    for n in tree.nodes:
        if n.type=='BUMP' and not n.inputs['Strength'].is_linked:
            old['Bump']=n.inputs['Strength'].default_value;n.inputs['Strength'].default_value=bump
    sock=bs.inputs['Base Color']
    if gain!=1:
        col=tree.nodes.new('ShaderNodeMixRGB');col.label='AT | Dye luminance'
        col.location=(bs.location.x-208,bs.location.y-50)
        col.blend_type='MULTIPLY';col.inputs[0].default_value=1
        if sock.is_linked:tree.links.new(sock.links[0].from_socket,col.inputs[1])
        else:col.inputs[1].default_value=sock.default_value
        col.inputs[2].default_value=(gain,gain,gain,1.)
        tree.links.new(col.outputs[0],sock)
    return old
