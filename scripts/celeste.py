"""Celeste. Original, procedural, static Blender study. Run only in a new background process."""
import bpy as b, math, sys, os, json
from math import pi, sin, cos, sqrt, exp, atan2
from mathutils import Vector
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from portable_guides import hairwalls, ornament
out=Path(sys.argv[sys.argv.index('--')+1]).resolve()
assert b.app.background
if (out/'Celeste.blend').exists(): raise FileExistsError('Use a fresh output directory for the sample')
b.ops.wm.read_factory_settings(use_empty=True)
sc=b.context.scene
sc.unit_settings.system='METRIC'
sc.unit_settings.scale_length=.121
def rgb(h):
    return tuple(((int(h[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4))
def mat(n,h,rough=.48,metal=0,emit=0):
    m=b.data.materials.new(n);m.use_nodes=True
    col=(*rgb(h),1);m.diffuse_color=col
    bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=col
    bs.inputs['Roughness'].default_value=rough;bs.inputs['Metallic'].default_value=metal
    bs.inputs['Specular IOR Level'].default_value=.22 if not metal else .55
    if emit:
        bs.inputs['Emission Color'].default_value=col;bs.inputs['Emission Strength'].default_value=emit
    return m
skin=mat('Porcelain','ffcfbd',.62,0,.065);face=skin.copy();face.name='Porcelain • blush'
bs=face.node_tree.nodes.get('Principled BSDF');node=face.node_tree.nodes.new('ShaderNodeVertexColor');node.layer_name='Rouge'
face.node_tree.links.new(node.outputs[0],bs.inputs['Base Color'])
rose=mat('Contour','c27775');lip=mat('Rosewater','ec8588');mouth=mat('Smile','742f47')
ink=mat('Kohl','21142a',.72);white=mat('Sclera','ffefeb',.55,0,.20)
gold=mat('Champagne','ffbf57',.26,.72,.05);pale=mat('Alabaster','fff2d8',.4,0,.03)
jade=mat('Lagoon','12cacc',.22,.32,.22);glint=mat('Starlight','fffbdc',.18,0,1.7)
velvet=mat('Midnight','171a35');cloth=mat('Indigo','293052');teal=mat('Twill','116074');lining=mat('Marine','173853')
hair=[mat('Ink blue','172242'),mat('Prussian','193558'),mat('Peacock','1c4e6d'),mat('Patina','216584'),mat('Glacier','50b6bd')]
void=mat('Pupil','11162f');ir=[mat('Iris '+str(i),h,.38,0,.18) for i,h in enumerate(['142040','11617a','0da3b0','56ded4','ffda89'])]
def section(name):
    global col
    col=b.data.collections.new(name);sc.collection.children.link(col)
def link(o):
    col.objects.link(o)
    return o
def obj(n,v,f,m,sub=0,thick=0):
    d=b.data.meshes.new(n);d.from_pydata(v,[],f);d.update()
    o=link(b.data.objects.new(n,d));d.materials.append(m)
    d.polygons.foreach_set('use_smooth',[True]*len(f))
    if thick:
        a=o.modifiers.new('Lining','SOLIDIFY');a.thickness=thick;a.offset=0
    if sub:
        a=o.modifiers.new('Silhouette','SUBSURF');a.levels=min(1,sub);a.render_levels=sub
    return o
def ball(n,p,r,m,rot=(0,0,0),segs=24):
    b.ops.mesh.primitive_uv_sphere_add(segments=segs,ring_count=segs//2,location=p)
    o=b.context.object;o.name=n;o.scale=r;o.rotation_euler=rot
    for c in list(o.users_collection): c.objects.unlink(o)
    link(o);o.data.materials.append(m)
    o.data.polygons.foreach_set('use_smooth',[True]*len(o.data.polygons));return o
def line(n,pts,r,m,rad=None,cyclic=False):
    c=b.data.curves.new(n,'CURVE');c.dimensions='3D';c.resolution_u=10;c.bevel_depth=r;c.bevel_resolution=3;c.use_fill_caps=True
    a=c.splines.new('BEZIER');a.bezier_points.add(len(pts)-1);a.use_cyclic_u=cyclic
    for j,(bp,p) in enumerate(zip(a.bezier_points,pts)):
        bp.co=p;bp.handle_left_type=bp.handle_right_type='AUTO';bp.radius=rad[j] if rad else 1
    o=link(b.data.objects.new(n,c));o.data.materials.append(m);return o
def band(n,z,w,d,y,r,m,x=0,wave=0):
    return line(n,[(x+w*sin(t),y-d*cos(t),z-wave*cos(t)) for t in [i*pi/16 for i in range(32)]],r,m,cyclic=True)
def grid(n,R,N,fn,m,sub=1,wrap=True,cap=True,thick=0):
    v=[fn(i,j) for i in range(R) for j in range(N)]
    f=[(a*N+j,a*N+(j+1)%N,(a+1)*N+(j+1)%N,(a+1)*N+j) for a in range(R-1) for j in range(N if wrap else N-1)]
    if cap:f+=[tuple(reversed(range(N))),tuple(range((R-1)*N,R*N))]
    return obj(n,v,f,m,sub,thick)
def loft(n,A,m,N=32,sub=2,detail=None):
    def fn(i,j):
        z,w,d,*p=A[i];y,x=(p+[0,0])[:2];t=2*pi*j/N
        if detail:return detail(i,t,x,y,z,w,d)
        return (x+w*sin(t),y-d*cos(t),z)
    return grid(n,len(A),N,fn,m,sub)
def interp(A,z):
    for i in range(1,len(A)):
        if z<=A[i][0]:
            p=A[max(0,i-2)];q=A[i-1];r=A[i];s=A[min(len(A)-1,i+1)];h=r[0]-q[0];t=max(0,(z-q[0])/h)
            return [q[k]+(r[k]-q[k])*t*t*(3-2*t)+h*t*(1-t)*((1-t)*(r[k]-p[k])/(r[0]-p[0])-t*(s[k]-q[k])/(s[0]-q[0])) for k in range(1,len(q))]
    return A[-1][1:]
section('01   /   PORTRAIT')
A=[(-.01,.045,-.60,.025),(.035,.204,-.435,.255),(.14,.385,-.232,.52),(.31,.59,-.072,.73),(.55,.76,.005,.842),(.83,.84,.04,.872),(1.1,.884,.05,.919),(1.45,.907,.065,.98),(1.8,.826,.084,.9),(2.09,.585,.06,.624),(2.245,.262,.055,.26),(2.28,.024,.05,.023)]
def gauss(x,z,u,h):return exp(-((x/u)**2+(z/h)**2))
def depth(x,z):
    w,y,d=interp(A,z)
    return y-d*max(0,1-(x/w)**2)**.42-.129*gauss(x,z-.605,.091,.084)-.049*gauss(x,z-.73,.085,.212)-.044*gauss(x,z-.358,.194,.09)+.045*gauss(abs(x)-.388,z-.878,.27,.16)-.035*gauss(abs(x)-.44,z-.622,.28,.14)
def head(i,j):
    z=-.01+2.29*i/128;t=j*pi/96;w,y,d=interp(A,z);x=w*sin(t)
    return (x,depth(x,z) if cos(t)>0 else y-d*cos(t),z)
o=grid('Face • sculpt',129,192,head,face,1)
attr=o.data.color_attributes.new(name='Rouge',type='FLOAT_COLOR',domain='POINT')
for i,v in enumerate(o.data.vertices):
    x,y,z=v.co
    q=(.55*gauss(abs(x)-.493,z-.644,.224,.105)+.32*gauss(x,z-.595,.095,.06)+.41*gauss(abs(x)-.42,z-1.018,.31,.11)+.36*gauss(x,z-.345,.184,.066)) if y<-.29 else 0
    attr.data[i].color=(*[a+(b-a)*q for a,b in zip(rgb('ffd5bf'),rgb('f26172'))],1)
def trace(n,pts,r,m,rad=None,h=.014):
    line(n,[(x,depth(x,z)-h,z) for x,z in pts],r,m,rad)
trace('Cupid',[(-.174,.37),(-.103,.356),(0,.344),(.102,.356),(.174,.376)],.011,mouth,[.1,.87,1,.87,.1])
trace('Tint',[(-.118,.334),(0,.322),(.118,.337)],.018,lip,[.02,1,.02])
trace('Gloss',[(-.06,.319),(-.024,.314),(.026,.318)],.005,pale,[.03,1,.05],.036)
for sgn in (-1,1):
    ball('Ear',(sgn*.86,.014,.689),(.17,.113,.292),skin,(0,.24*sgn,0))
    ball('Concha',(sgn*.926,-.086,.71),(.075,.026,.168),rose,(0,.24*sgn,0))
    trace('Nostril',[(sgn*.03,.55),(sgn*.056,.545),(sgn*.077,.559)],.007,rose,[.05,1,.05],.004)
    def lids(t):
        x=.136+.531*t;w=max(0,sin(pi*t))**.74
        return x,.827+.079*t-.113*w,.827+.079*t+.169*w
    def eyeY(x,z):
        return depth(x,z)-.016-.061*max(0,1-((abs(x)-.406)/.27)**2-((z-.895)/.171)**2)
    def ep(i,j):
        x,lo,hi=lids(j/48);z=lo+(hi-lo)*i/18
        return (sgn*x,eyeY(x,z),z)
    grid('Eye • ivory',19,49,ep,white,1,False,False)
    def iris(i,j):
        t=2*pi*j/64;r=(i+.005)/28
        x=sgn*(.393+.151*r*sin(t));z=.893-.168*r*cos(t)
        return (x,eyeY(x,z)-.007,z)
    eye=grid('Iris • limbal ring',29,64,iris,void,0,True,False)
    for h in ir:eye.data.materials.append(h)
    for poly in eye.data.polygons:
        i=poly.index//64;v=cos(2*pi*(poly.index%64+.5)/64)
        poly.material_index=0 if i>24 or i<12 else (1 if v<-.35 else 2 if v<.12 else 3 if v<.48 else 4 if i>17 else 5)
    for xx,zz,w,h,m in [(-.066,.963,.039,.032,glint),(.068,.827,.014,.019,glint),(-.018,.993,.012,.012,white),(.004,.776,.044,.008,ir[4])]:
        x=.393*sgn+xx
        ball('Catchlight',(x,eyeY(x,zz)-.022,zz),(w,.012,h),m,(0,-.24,sgn*.39))
    pts=[];lower=[]
    for j in range(13):
        t=j/12;x,a,z=lids(t)
        pts.append((sgn*x,eyeY(x,z)-.038,z));lower.append((sgn*x,eyeY(x,a)-.02,a))
    line('Upper lid',pts,.029,ink,[.1,.4,.6,.72,.86,.93,1,1.1,1.13,1.18,1.16,.87,.15])
    line('Waterline',lower,.008,mouth,[.08,.18,.1,.1,.12,.18,.4,.6,.8,1,1.1,1.35,.2])
    for j in range(3):
        x,a,z=lids(.82+.065*j)
        trace('Wing',[(sgn*(x-.052),z-.002),(sgn*x,z),(sgn*(x+.094),z+.077-.013*j)],.026,ink,[.6,1,.008],.064)
    trace('Fold',[(sgn*x,z) for x,z in [(.2,1.036),(.355,1.102),(.506,1.11),(.635,1.073)]],.008,rose,[.1,.95,1,.05])
    trace('Brow',[(sgn*x,z) for x,z in [(.157,1.18),(.295,1.215),(.478,1.259),(.614,1.254),(.68,1.218)]],.026,hair[0],[.36,1,.82,.48,.05],.023)
    for k in range(4):
        x=sgn*(.442+.051*k)
        trace('Rouge',[(x-.012,.631),(x+.012,.676)],.004,rose,[.4,.9],.006)
section('02   /   CUT • Rails')
def cap(i,j):
    t=j*pi/72
    a=(1.156+1.485*min(1,max(0,(.83-cos(t))/.76)))*(.999-i*.998/48)
    return (1.035*sin(a)*sin(t),.076-1.127*sin(a)*cos(t),1.21+1.217*cos(a))
grid('Cap',49,144,cap,hair[0],1,True,False,.046)
pairs=[];dyes=[]
def lock(n,pts,m,angle=0,fil=True):
    left=[];right=[];spec=[]
    for x,y,z,w in pts:
        left.append((x-w*cos(angle),y-w*sin(angle),z))
        right.append((x+w*cos(angle),y+w*sin(angle),z))
        spec.append((x+.33*w*cos(angle)+.034*sin(angle),y+.33*w*sin(angle)-.034*cos(angle),z))
    pairs.append((n,left,right));dyes.append(m)
    if fil:line('Silk',spec,.009,hair[3] if m!=hair[3] else hair[4],[.04]+[.76]*(len(pts)-2)+[.02])
for i in range(19):
    a=1.07+4.143*i/18;D=.14*cos(i*2.5)
    knots=[]
    for rad,z,w in [(.034,2.431,.029),(.46,2.341,.125),(.89,1.919,.183),(1.032,1.36,.206),(1.055,.64,.182),(1.003,.155,.154),(.902,-.215+D,.084),(.83,-.33+D,.006)]:
        t=a+.07*sin(i*3.72+z)
        knots.append((rad*sin(t),.078-1.11*rad*cos(t),z,w))
    lock('Bob %02d'%i,knots,hair[1+i%2],a)
for sgn in [-1,1]:
    def fringe(n,coords,j,ang=0,fil=True):
        lock(n,[(sgn*x,y,z,w) for x,y,z,w in coords],hair[j],sgn*ang,fil)
    fringe('Cheek',[(.102,-.158,2.398,.04),(.529,-.61,2.122,.13),(.827,-.599,1.65,.152),(.905,-.541,1.097,.125),(.89,-.56,.49,.105),(.827,-.632,.102,.055),(.733,-.716,-.086,.003)],2,.61)
    fringe('Taper',[(.22,-.226,2.367,.076),(.706,-.533,2.037,.13),(.963,-.434,1.52,.106),(1.047,-.376,.795,.098),(1.062,-.398,.231,.078),(.989,-.47,-.196,.006)],1,.84)
    fringe('Framing',[(.044,-.266,2.38,.079),(.362,-.754,2.181,.159),(.64,-.871,1.817,.164),(.77,-.765,1.356,.101),(.811,-.72,.949,.065),(.819,-.73,.586,.024),(.845,-.726,.427,.002)],1,.45)
    fringe('Wisps',[(.139,-.328,2.354,.035),(.58,-.82,1.959,.075),(.738,-.855,1.503,.051),(.732,-.832,1.078,.022),(.695,-.733,.807,.003)],3,.36,False)
    fringe('Curtain',[(.025,-.288,2.377,.07),(.235,-.756,2.232,.183),(.479,-1.011,1.883,.185),(.564,-1.01,1.553,.164),(.595,-.997,1.343,.102),(.646,-.929,1.147,.003)],2,.28)
    fringe('Part',[(.012,-.319,2.396,.064),(.103,-.732,2.26,.165),(.215,-1.012,1.954,.196),(.255,-1.109,1.684,.169),(.337,-1.108,1.451,.112),(.442,-1.077,1.304+.054*sgn,.006)],1,.12)
    line('Flyaway',[(sgn*.53,-.65,2.18),(sgn*.921,-.578,1.743),(sgn*1.093,-.528,.87),(sgn*1.023,-.592,.177),(sgn*1.08,-.573,-.094)],.012,hair[3],[.02,.94,.74,.58,.02])
lock('Center',[(0,-.388,2.378,.056),(-.089,-.815,2.233,.121),(-.022,-1.111,1.834,.139),(.009,-1.14,1.48,.144),(-.063,-1.097,1.277,.062),(-.148,-1.057,1.118,.002)],hair[2])
line('Cowlick',[(.132,.058,2.334),(-.11,.039,2.563),(-.436,.02,2.612),(-.543,-.068,2.478),(-.419,-.138,2.442)],.036,hair[2],[.667,1,.6,.38,.02])
for i,(v,f) in enumerate(hairwalls(pairs,out/'Locks.json',.062)):
    o=obj(pairs[i][0],v,f,dyes[i],2,.04);o['guide_group']=i
section('03   /   ASTRAL')
ornament(obj, gold, jade)
def star(x,y,z,r,m=gold):
    v=[(x,y-.022,z)]+[(x+r*(.24 if i%2 else .76)*sin(pi*i/4),y,z+r*(.24 if i%2 else 1)*cos(pi*i/4)) for i in range(8)]
    return obj('Polaris',v,[(0,1+(i+1)%8,i+1) for i in range(8)],m,0,.015)
ball('Brooch • bezel',(0,-.532,-1.06),(.21,.055,.21),teal)
for j in range(8):
    t=j*pi/4
    ball('Bead',(.196*sin(t),-.613,-1.06+.196*cos(t)),(.019,)*3,pale)
for u,vv in [(.137,0),(-.137,0),(0,.143),(0,-.143)]:star(u,-.617,-1.06+vv,.057)
for i in range(2):
    line('Barrette',[(.767,-.928,1.509+i*.113),(.912,-.744,1.62+i*.103),(1,-.539,1.71+i*.09)],.016,gold)
star(.825,-.911,1.622,.155);ball('Aqua',(.825,-.947,1.622),(.041,.027,.05),jade)
for S in (-1,1):
    line('Pendant',[(S*.94,-.27,.571),(S*1.019,-.569,.459),(S*1.046,-.623,.075)],.009,gold)
    ball('Stud',(S*1.018,-.581,.447),(.049,)*3,gold)
    star(S*1.046,-.631,.019,.127)
    ball('Drop',(S*1.046,-.634,-.139),(.035,.035,.075),jade)
section('04   /   ATELIER')
loft('Neck',[(-1.43,.52,.304,.028),(-.93,.298,.281,.028),(-.52,.292,.288,.036),(.107,.276,.323,.126),(.43,.419,.364,.14)],skin)
body=[(-4.99,.86,.568,.08),(-4.55,1.02,.611,.063),(-4.02,.941,.548,.044),(-3.31,.728,.474,.023),(-2.87,.673,.45,.012),(-2.51,.766,.484,.017),(-2.04,.982,.637,-.058),(-1.777,1.034,.673,-.07),(-1.49,1.065,.589,-.034),(-1.22,1.158,.469,.011),(-1.062,1.099,.415,.048),(-.861,.546,.36,.034),(-.768,.38,.337,.018),(-.634,.351,.345,.026),(-.434,.37,.346,.036),(-.426,.364,.342,.036)]
loft('Bodice',body,velvet,64)
band('Stand collar',-.443,.37,.35,.036,.023,gold)
band('Braid',-.532,.367,.355,.035,.01,gold)
for S in (-1,1):
    line('Corsage',[(S*.06,-.557,-1.133),(S*.36,-.617,-1.461),(S*.456,-.714,-1.869),(S*.342,-.542,-2.391),(S*.236,-.457,-2.987)],.021,gold)
    line('Facing',[(S*.285,-.17,-.837),(S*.681,-.324,-1.089),(S*.766,-.512,-1.723),(S*.618,-.49,-2.117),(S*.488,-.364,-2.88)],.054,teal)
    for h in (0,.124):
        line('Chain',[(S*.121,-.614,-1.058-h/2),(S*.427,-.584,-1.237-h),(S*.874,-.501,-1.227-h),(S*1.189,-.417,-1.194)],.011,gold)
    ball('Clasp',(S*1.189,-.422,-1.194),(.064,.049,.065),gold)
    ball('Stud',(S*1.189,-.455,-1.194),(.037,.028,.037),jade)
    # Ivory mantle
    loft('Mantle',[(z,w,d,y,S*x) for z,w,d,y,x in [(-1.936,.522,.57,.031,1.265),(-1.911,.524,.584,.031,1.265),(-1.424,.467,.517,.02,1.185),(-1.091,.441,.462,.027,1.029),(-.898,.339,.375,.05,.796),(-.793,.264,.349,.046,.47),(-.751,.224,.312,.039,.287)]],pale)
    for j in [0,.091]:band('Gilt hem',-1.909+j,.523-j*.11,.584-j*.11,.031,.019 if not j else .012,gold,S*(1.265-j*.155))
    star(S*1.294,-.544,-1.638,.139)
    line('Filigree',[(S*1.294,-.538,-1.638),(S*1.29,-.553,-1.761),(S*1.293,-.571,-1.919)],.012,gold)
    line('Yoke',[(S*.269,-.212,-.815),(S*.654,-.32,-.918),(S*.967,-.372,-1.023),(S*1.189,-.417,-1.194)],.024,gold)
    # Sleeves and gloves
    def limb(n,knots,m):return loft(n,[(z,w,d,y,S*x) for z,x,y,w,d in knots],m)
    limb('Sleeve',[(-4.833,1.957,-.261,.168,.182),(-4.54,1.881,-.192,.212,.219),(-4.066,1.772,-.112,.251,.239),(-3.601,1.676,-.043,.269,.258),(-3.205,1.574,.036,.224,.232),(-2.885,1.476,.04,.246,.254),(-1.876,1.257,.036,.325,.336),(-1.223,1.051,.03,.296,.328)],cloth)
    for z,x,y,r in [(-4.581,1.894,-.203,.222),(-4.708,1.93,-.24,.201),(-3.183,1.574,.032,.237)]:
        band('Bands',z,r,r,y,.024,gold,S*x)
    limb('Palm',[(-5.301,2.051,-.321,.184,.106),(-5.118,2.02,-.309,.207,.119),(-4.813,1.952,-.26,.155,.148),(-4.674,1.91,-.224,.171,.161)],velvet)
    for k in range(4):
        x=1.914+.088*k;z=-5.59-[.056,.119,.071,0][k]
        limb('Digit',[(z,x+.079,-.274,.022,.022),(z+.053,x+.076,-.296,.039,.045),(-5.393,x+.03,-.317,.044,.051),(-5.18,x,-.319,.048,.061)],velvet)
    line('Thumb',[(S*1.917,-.302,-4.933),(S*1.811,-.383,-5.112),(S*1.781,-.394,-5.284)],.077,velvet,[1,.92,.54])
    star(S*2,-.434,-5.051,.078)
    line('Back piping',[(S*.292,.319,-.706),(S*.675,.427,-1.169),(S*.729,.522,-1.826),(S*.479,.432,-2.511),(S*.322,.484,-3)],.019,gold)
    for j in range(3):
        line('Lace',[(.311*S,.476,-2.497-.162*j),(0,.507,-2.57-.162*j),(-.311*S,.474,-2.647-.162*j)],.018,teal)
for j in range(4):
    z=-1.54-j*.322;w,d,y=interp(body,z)
    ball('Pearl',(0,y-d-.022,z),(.045,.036,.048),gold)
loft('Sash',[(-3.431,.807,.555,.02),(-3.399,.809,.556,.02),(-2.899,.717,.493,.009),(-2.881,.718,.49,.015)],teal)
for z,w,d in [(-3.4,.805,.554),(-2.909,.715,.494),(-3.299,.796,.545)]:band('Sash edge',z,w,d,.018,.026,gold)
star(0,-.561,-3.15,.285);ball('Cabochon',(0,-.606,-3.15),(.083,.039,.124),jade)
def pleat(z,w,d,t,k=1):
    a=max(0,min(1,(-z-3.35)/3.04));t1=t+.094*a
    r=(1+a*.047*cos(18*t1))*k
    return (w*sin(t)*r,.045-d*cos(t)*r,z+.38*cos(t)*a+.048*cos(18*t1)*a)
L=[(-6.559,1.866,1.539),(-6.54,1.867,1.535),(-6.311,1.793,1.491),(-5.686,1.641,1.344),(-4.912,1.41,1.063),(-4.332,1.241,.82),(-3.647,.891,.61),(-3.28,.769,.508)]
for k,m in [(1,lining),(.955,pale)]:
    grid('Knife pleats',len(L),180,lambda i,j:Vector(pleat(*L[i],j*pi/90,k))+Vector((0,0,-.171 if k<1 else 0)),m,2,True,False,.033)
for h,m,r in [(0,gold,.039),(.159,gold,.012),(.235,teal,.041)]:
    line('Scallop',[pleat(-6.55+h,1.869-h*.28,1.54-h*.244,t*pi/108,1.009) for t in range(216)],r,m,cyclic=True)
for i in range(18):
    t=i*pi/9-.094
    x,y,z=pleat(-6.055,1.736,1.42,t,1.024)
    a=star(x,y,z,.153 if i%2==0 else .092)
    for v in a.data.vertices:
        dx=v.co.x-x;dy=v.co.y-y;v.co.x=x+dx*cos(t)-dy*sin(t);v.co.y=y+dx*sin(t)+dy*cos(t)
    line('Godet',[pleat(z,w,d,t+.094*(1-min(1,(-z-3.35)/3.04)),1.009) for z,w,d in L[3:]],.012,teal)
for S in (-1,1):
    x=S*.583
    loft('Tights',[(z,w,d,y,x+S*dx) for z,w,d,y,dx in [(-11.426,.196,.237,.004,.089),(-10.671,.219,.236,.072,.048),(-9.36,.345,.357,.124,0),(-8.873,.352,.376,.112,-.025),(-8.206,.309,.316,-.052,-.05),(-7.987,.336,.346,-.049,-.05),(-7.62,.364,.382,.007,-.056),(-6.299,.453,.489,.03,-.04),(-4.483,.553,.574,.033,-.072)]],velvet)
    x=S*.644
    loft('Boot',[(z,w,d,y,x) for z,w,d,y in [(-11.738,.344,.638,-.232),(-11.65,.357,.681,-.242),(-11.443,.356,.703,-.244),(-11.337,.304,.537,-.119),(-11.158,.267,.327,.039),(-10.891,.249,.291,.056),(-10.363,.288,.303,.09),(-9.312,.425,.452,.113),(-9.283,.42,.453,.113)]],cloth)
    loft('Sole',[(-11.811,.355,.708,-.24,x),(-11.74,.369,.709,-.243,x),(-11.619,.355,.702,-.241,x)],ink)
    for z,w,d,y in [(-11.643,.36,.701,-.237),(-10.828,.27,.298,.05),(-9.317,.423,.458,.113),(-9.477,.411,.44,.113)]:
        band('Spat trim',z,w,d,y,.021,gold,x)
    star(x,-.335,-9.751,.171)
section('05   /   STUDIO')
def look(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
cam=link(b.data.objects.new('Portrait',b.data.cameras.new('Portrait')));cam.data.type='ORTHO';sc.camera=cam
cam.location=(3.9,-14,1.62);look(cam,(0,0,.341));cam.data.ortho_scale=5.1
def light(n,p,strength,size,h,target):
    data=b.data.lights.new(n,'AREA');o=link(b.data.objects.new(n,data));o.location=p;look(o,target)
    data.energy=strength;data.shape='DISK';data.size=size;data.color=rgb(h)
light('Window',(-4,-5,6),840,5,'fff0d9',(0,0,0))
light('Bounce',(4,-4,1.2),382,4,'d1efff',(0,0,0))
light('Cyan edge',(2,2.8,4),1080,3,'a1e8ff',(0,0,0))
light('Amber edge',(-4,1.7,1),714,3,'ffdcb0',(0,0,0))
light('Lower',(-3,-4,-5),592,5,'d8e5ff',(0,0,-6))
light('Spots',(3,2,-6),804,4,'a7e3ff',(0,0,-7))
light('Boots',(2,-4,-9),435,4,'ffeecf',(0,0,-10))
world=sc.world=b.data.worlds.new('Mist');world.use_nodes=True;W=world.node_tree
bg=W.nodes.get('Background');bg.inputs[0].default_value=(.46,.56,.72,1);bg.inputs[1].default_value=.54
mix=W.nodes.new('ShaderNodeMixShader');bg2=W.nodes.new('ShaderNodeBackground');bg2.inputs[0].default_value=(.49,.674,.78,1)
W.links.new(W.nodes.new('ShaderNodeLightPath').outputs[0],mix.inputs[0]);W.links.new(bg.outputs[0],mix.inputs[1]);W.links.new(bg2.outputs[0],mix.inputs[2]);W.links.new(mix.outputs[0],W.nodes.get('World Output').inputs[0])
sc.render.engine='CYCLES';sc.cycles.samples=12;sc.cycles.use_denoising=True;sc.cycles.max_bounces=3
sc.render.resolution_percentage=100;sc.render.resolution_x=1080;sc.render.resolution_y=1280
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
b.ops.object.select_all(action='DESELECT')
for screen in b.data.screens:
    for ar in screen.areas:
        if ar.type=='VIEW_3D':
            v=ar.spaces.active;v.overlay.show_overlays=False;v.shading.color_type='MATERIAL'
            v.region_3d.view_perspective='CAMERA'
sc['design']='Celeste / original adult atelier study'
sc['portable_locks']=len(pairs)
b.context.preferences.filepaths.file_preview_type='NONE'
b.context.preferences.filepaths.save_version=0
b.ops.wm.save_as_mainfile(filepath=str(out/'Celeste.blend'))
print('Saved',len(sc.objects),len(pairs))
