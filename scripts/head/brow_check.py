import bpy as b, numpy as np,sys,json
from pathlib import Path
sys.dont_write_bytecode=True
folder,out=sys.argv[sys.argv.index('--')+1:][:2]
sys.path.insert(0,str(Path(__file__).parent))
if Path(out).exists():raise FileExistsError(out)
from bridge import coords,pose
rec={}
for f in sorted(Path(folder).glob('*.blend')):
    if f.name=='HeadMaster.blend':continue
    b.ops.wm.open_mainfile(filepath=str(f),use_scripts=False,load_ui=False)
    s=b.context.scene
    h=next(o for o in s.objects if o.name.startswith('Head •'))
    rec[f.stem]={}
    for label,d in [('base',{}),('blink',{'blink':1}),('half',{'blink':.5}),('expression',{'blink':.44,'lookX':.62,'lookZ':.34,'brow':.37,'angle':-.24,'wide':.31,'openness':.34}),('adjust',{'jaw':-.48,'taper':-.35,'length':-.55,'projection':.24,'angle':-.4,'iris':.57,'lookX':-.52,'brow':.43,'smile':.53,'browArch':.35,'openness':.48,'midface':-.42,'zygoma':-.42}),('low',{'blink':1,'brow':-.65}),('lowest',{'blink':1,'brow':-1})]:
        pose(s,h,d)
        dg=b.context.evaluated_depsgraph_get()
        brow=np.concatenate([coords(s.objects['Brow.'+i].evaluated_get(dg).data.vertices) for i in ('L','R')])
        H=h.evaluated_get(dg)
        delta=[]
        for x,y,z in brow:
            ok,pt,_,_=H.ray_cast((float(x),-5,float(z)),(0,1,0))
            if ok:delta.append(float((pt.y-y)*40))
        if len(delta)!=len(brow):raise ValueError('brow extended beyond forehead')
        rec[f.stem][label]=[round(min(delta),4),sum(q<0 for q in delta)]
    print('BROW',f.stem,rec[f.stem],flush=True)
if not rec: raise ValueError('select a folder containing new masters')
with open(out,'x') as q: json.dump(rec,q,indent=1)
