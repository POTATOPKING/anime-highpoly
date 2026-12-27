"""Compute a bounded, smooth fitting field from the registered orthographic design and the first trial."""
from pathlib import Path
from PIL import Image
from scipy.ndimage import gaussian_filter1d
import numpy as np,json
d=Path(__file__).resolve().parent.parent
im=np.asarray(Image.open(d/'Reference/Original.png').convert('RGB')).mean(2)
w=json.loads((d/'Data/Trial.json').read_text())['V15']
output={}
for name,r0,r1,x0,x1,sig,lim in [('puff',245,301,78,272,3.1,10.),('waist',317,345,125,222,2.7,6.),('legs',532,758,90,255,5.2,6.),('depth',532,758,400,551,6.3,5.)]:
    observed=np.array([np.ptp(np.where(row<180)[0])+1 for row in im[r0:r1,x0:x1]])
    width=np.asarray(w[name])
    val=gaussian_filter1d(np.clip(observed-width,-lim,lim),sig,mode='nearest')*.95
    if name=='depth':val=val/width
    output[name]=dict(first=r0+.5,values=val.round(7).tolist())
(d/'Data/Contour.json').write_text(json.dumps(output,indent=1))
