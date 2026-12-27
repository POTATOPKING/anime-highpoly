"""Offline review of 28 near-frontal proposals. Source image is embedded unchanged."""
import argparse,base64,json,hashlib
from pathlib import Path
from PIL import Image
a=argparse.ArgumentParser(description=__doc__)
a.add_argument('image',type=Path); a.add_argument('points',type=Path); a.add_argument('html',type=Path)
args=a.parse_args()
d=json.loads(args.points.read_text(encoding='utf-8-sig'))
raw=args.image.read_bytes()
if hashlib.sha256(raw).hexdigest()!=d['sha256']:raise ValueError('different image')
with Image.open(args.image) as im:
    if im.format not in ('PNG','JPEG','WEBP'):raise ValueError('use png, jpg or webp')
    mime=Image.MIME[im.format]
page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>28 点复核</title><style>
body{max-width:920px;background:#f8f7f3;margin:4vw auto;padding:12px;color:#202f32;font:15px/1.7 'Microsoft YaHei',sans-serif}h1{font-weight:580}button{cursor:pointer;border:1px solid #c3d2ce;border-radius:6px;background:white;padding:10px;color:inherit;margin:0 4px 6px 0}button.a{background:#115f5c;color:white}button.warn{color:#a14724;border-color:#e8ab88}canvas{background:white;display:block;width:100%;touch-action:none;cursor:crosshair}#info{font:14px/2 monospace}b{color:#ac4525}nav{margin-bottom:10px}#pts button{width:45px;padding:6px}</style>
<h1>正脸点位复核</h1><p>青色为候选点，<b>橙色建议优先复核</b>。下方选择编号可高亮，拖动点位修正。导出的 JSON 保留原始候选和当前二维坐标。只有所有点都看过并修正后才点确认。</p>
<nav><button id="zoom">切换全图</button><button id="reset">还原选中点</button><button id="draft">保存草稿</button><button class="a" id="done">全部确认并导出</button></nav>
<canvas id="cv"></canvas><div id="info"></div><div id="pts"></div><p>原图左上角为原点，向右和向下为正方向。复核结果仅供镜头配准和定点参考，三维深度另行确定。</p>
<script>
const data=DATAHERE, im=new Image(), $=id=>document.getElementById(id),cv=$('cv'),ctx=cv.getContext('2d'),[W,H]=data.size;
const orig=data.points.map(p=>(p.proposed||p.xy).slice());let idx=data.review[0]??0,full=false,drag=false,x0,y0,s;
function draw(){
 const [x,y,u,v]=data.boxes[0],pad=(u-x)*.16;
 x0=full?0:Math.max(0,x-pad);y0=full?0:Math.max(0,y-pad);
 const w=(full?W:Math.min(W,u+pad))-x0,h=(full?H:Math.min(H,v+pad))-y0;
 cv.width=1600; s=cv.width/w;cv.height=Math.round(h*s);ctx.drawImage(im,-x0*s,-y0*s,W*s,H*s);
 for(const p of data.points){
  const X=(p.xy[0]-x0)*s,Y=(p.xy[1]-y0)*s;
  ctx.beginPath();ctx.arc(X,Y,p.id===idx?14:8,0,Math.PI*2);ctx.lineWidth=3;ctx.strokeStyle='#fff';ctx.fillStyle=p.review?'#e75421':'#0a9186';ctx.fill();ctx.stroke();
  if(p.id===idx){ctx.strokeStyle='#182a36';ctx.beginPath();ctx.arc(X,Y,19,0,Math.PI*2);ctx.stroke()}
  $('pt'+p.id).className=p.id===idx?'a':p.review?'warn':'';
 }
 const p=data.points[idx];$('info').textContent='#'+p.id+'   x '+p.xy[0].toFixed(2)+'   y '+p.xy[1].toFixed(2)+'   分数 '+p.score.toFixed(3)+'   最大漂移 '+p.max_shift_px.toFixed(2)+' px';
}
for(const p of data.points){const b=document.createElement('button');b.id='pt'+p.id;b.textContent=p.id;b.onclick=()=>{idx=p.id;draw()};$('pts').append(b)}
const pos=e=>{const r=cv.getBoundingClientRect();return [(e.clientX-r.left)*cv.width/r.width/s+x0,(e.clientY-r.top)*cv.height/r.height/s+y0]};
cv.onpointerdown=e=>{const [x,y]=pos(e);let dist=30;
for(const p of data.points){const d=s*Math.hypot(x-p.xy[0],y-p.xy[1]);if(d<dist){idx=p.id;dist=d}}
if(dist<30){cv.setPointerCapture(e.pointerId);drag=true;draw()}};
cv.onpointermove=e=>{if(drag){const [x,y]=pos(e);data.points[idx].xy=[Math.min(W-1,Math.max(0,x)),Math.min(H-1,Math.max(0,y))];draw()}};
cv.onpointerup=cv.onpointercancel=()=>drag=false;
$('reset').onclick=()=>{data.points[idx].xy=orig[idx].slice();draw()};
$('zoom').onclick=()=>{full=!full;$('zoom').textContent=full?'切换脸部':'切换全图';draw()};
function output(ok){
 data.approved=ok; data.points.forEach((p,i)=>p.proposed=orig[i]);
 const a=document.createElement('a');a.download=ok?'approved_2d.json':'draft_2d.json';a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
$('done').onclick=()=>output(true);$('draft').onclick=()=>output(false);
im.onload=draw;im.src="data:MIMEHERE;base64,IMAGEHERE";
</script></html>"""
with args.html.open('x',encoding='utf8') as out:
    out.write(page.replace('MIMEHERE',mime).replace('IMAGEHERE',base64.b64encode(raw).decode()).replace('DATAHERE',json.dumps(d,allow_nan=False).replace('<',chr(92)+'u003c')))
