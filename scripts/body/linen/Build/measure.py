from pathlib import Path
import numpy as np,json
from PIL import Image
p=Path(__file__).resolve().parent.parent
im=np.asarray(Image.open(p/'Reference/Original.png').convert('RGB')).mean(2)
w=json.loads((p/'Data/Widths.json').read_text())
result={}
for name,y1,y2,x1,x2 in [('puff',245,301,78,272),('waist',317,345,125,222),('legs',532,758,90,255),('depth',532,758,400,551)]:
    result[name]={}
    for threshold in (160,180,200):
        A=np.asarray([np.ptp(np.where(a<threshold)[0])+1 for a in im[y1:y2,x1:x2]])
        info={}
        for k in w:
            B=np.array(w[k][name],float)
            info[k]=dict(rows=len(A),reference=float(A.mean()),projection=float(np.mean(B)),mae=float(np.mean(abs(B-A))))
        result[name][threshold]=info
    print(name,[(k,round(v['mae'],2),round(v['projection'],1),round(v['reference'],1)) for k,v in result[name][180].items()])
(p/'Data/Errors.json').write_text(json.dumps(result,indent=1))
