"""Run with CPython. Rebuild in a new folder from a trusted V14 Studio source."""
import sys,subprocess as sp,shutil,json,argparse
from pathlib import Path
ap=argparse.ArgumentParser()
ap.add_argument('--blender',required=True,type=Path)
ap.add_argument('--out',required=True,type=Path)
ap.add_argument('--base',type=Path,help='Path to Linen_V14_Studio.blend')
ap.add_argument('--settings',type=Path,help='Custom Data folder')
ap.add_argument('--adapt',action='store_true',help='Calculate rest widths on the modified body and garment support')
ap.add_argument('--render',action='store_true')
args=ap.parse_args()
here=Path(__file__).resolve().parent
lib=here/'Tools' if (here/'Tools/controls.py').exists() else here.parent
master=here/'Atelier.blend' if (here/'Atelier.blend').exists() else lib.parents[1]/'assets/body/Atelier.blend'
base=(args.base or here/'Base/Linen_V14_Studio.blend').resolve()
chosen=args.settings or here/'Data'
dest=args.out.resolve()
for file in (base,master,lib/'drape.py',args.blender):
    if not file.is_file():ap.error('Missing '+str(file))
dest.mkdir(parents=True,exist_ok=False)
shutil.copytree(here/'Build',dest/'Build')
data=dest/'Data';data.mkdir()
for file in ('Block.npz','Patterns.json','Controls.json','Fabrics.json','Contour.json','Target.json'):
    path=chosen/file
    shutil.copyfile(path if path.is_file() else here/'Data'/file,data/file)
def run(*cmd):sp.run(list(map(str,cmd)),check=True)
def blender(scene,job,*vals):run(args.blender,'-b',scene,'--python-exit-code','1','-P',dest/'Build'/job,'--',*vals)
run(sys.executable,'-B',dest/'Build/fit.py',lib,*(['--adapt'] if args.adapt else []))
out=dest/'Linen_Fit.blend'
blender(base,'build.py',lib,master,out)
blender(out,'contact.py',data/'Contact.json')
contact=json.loads((data/'Contact.json').read_text(encoding='utf8'))['contacts']
print('Recheck intersecting pairs',[(k,q['pairs']) for k,q in contact.items() if q['pairs']])
if args.render:blender(out,'render.py',dest/'Images','Fit',13,1,'Front','Side','Back','Dress','Bows')
print(out)
