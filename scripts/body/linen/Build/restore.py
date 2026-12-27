"""Apply a partial preset in Blender, or restore the delivery state using '-'. Never overwrite files."""
import sys,bpy as b,json,math
from pathlib import Path
def controller():
    return next(o for o in b.context.scene.objects if o.name=='AT | Body & Cloth')
def change(values):
    ctrl=controller()
    for k,v in values.items():
        if k not in ctrl or k[0] not in 'BF' or not math.isfinite(float(v)) or not (0 if k[:3] in ('F08','F09') else -1)<=float(v)<=1:raise ValueError(k)
    for k,v in values.items():ctrl[k]=float(v)
    ctrl.update_tag();b.context.view_layer.update()
def restore():
    default=b.context.scene.get('AT_saved')
    change(json.loads(default) if default else {k:0 for k in controller().keys() if k.startswith('B')})
if __name__=='__main__':
    if b.app.background:
        src,dst=sys.argv[sys.argv.index('--')+1:][:2]
        if Path(dst).exists():raise FileExistsError(dst)
        if src=='-':restore()
        else:change(json.loads(Path(src).read_text(encoding='utf-8-sig')))
        b.ops.wm.save_as_mainfile(filepath=str(Path(dst).resolve()),compress=True)
    else:restore()
