"""Inspect centerline occlusion on selected sweeps in a reopened Blender scene.
This is a ray visibility diagnostic, not a gap detector or a quality score.
"""
import bpy as b,sys,json
import numpy as np
from mathutils import Vector
from pathlib import Path
from itertools import groupby
def check(scene,data,keys,direction):
    out={};dg=b.context.evaluated_depsgraph_get()
    axis=Vector(direction)
    if axis.length==0:raise ValueError('view direction')
    axis.normalize()
    obs={r['id']:r for r in data['locks']}
    for key in keys:
        obj=scene.objects['Flow '+key]
        if not obj.visible_get() or obj.hide_render or any(abs(obj[k])>1e-6 for k in obj.keys() if k[:2].isdigit()):raise ValueError('expect visible zero sliders on '+obj.name)
        hits=[]
        # Skip the caps; centerline records are local to an unmodified sweep.
        for pt in obs[key]['center'][1:-1]:
            p=obj.matrix_world@Vector(pt)
            hit,loc,normal,face,ob,matrix=scene.ray_cast(dg,p+axis*max(obj.dimensions)*5,-axis)
            hits.append(ob.name if hit else None)
        same=[h==obj.name for h in hits]
        runs=[(flag,len(list(items))) for flag,items in groupby(same)]
        out[key]=dict(samples=len(hits),visible=sum(same),visible_runs=sum(1 for f,l in runs if f),longest_visible=max([0]+[l for f,l in runs if f]),first_hit=hits)
    return out
if __name__=='__main__':
    source,spec,dest=map(Path,sys.argv[sys.argv.index('--')+1:])
    q=json.loads(spec.read_text(encoding='utf8'))
    if not b.app.background:raise RuntimeError('use background mode')
    for o in b.context.scene.objects:
        if o.hide_render:o.hide_set(True)
        if o.type=='CURVE' and q.get('skip_curves'):o.hide_set(True)
    b.context.view_layer.update()
    result=check(b.context.scene,json.loads(source.read_text(encoding='utf8')),q['ids'],q['direction'])
    dest.write_text(json.dumps(result,ensure_ascii=False,indent=1),encoding='utf8')
    print([(k,v['visible_runs'],v['longest_visible']) for k,v in result.items()])
