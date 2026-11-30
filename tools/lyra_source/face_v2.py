"""Sculpted ranger face with inset almond eyes, modeled lids and a soft smile."""
from math import exp, sqrt

# A heart silhouette with a forward rounded chin and a distinct jaw/throat angle.
# Low face ring centres preserve a human profile instead of receding to the neck.
PROFILE=[(1.386,.012,.025,-.065),(1.400,.052,.063,-.055),
         (1.424,.092,.092,-.040),(1.459,.132,.123,-.018),
         (1.497,.164,.140,.002),(1.532,.183,.155,.006),
         (1.578,.187,.160,.008),(1.650,.181,.157,.010),
         (1.715,.158,.140,.014),(1.766,.114,.107,.016),
         (1.795,.045,.046,.017),(1.801,.003,.003,.017)]
def face_dims(z):
    for i,(a,b) in enumerate(zip(PROFILE,PROFILE[1:])):
        if z<=b[0]:
            t=max(0,min(1,(z-a[0])/(b[0]-a[0])))
            p=PROFILE[max(0,i-1)];q=PROFILE[min(len(PROFILE)-1,i+2)];dz=b[0]-a[0]
            h0=2*t**3-3*t*t+1;h1=t**3-2*t*t+t;h2=-2*t**3+3*t*t;h3=t**3-t*t
            return tuple(h0*a[k]+h1*dz*(b[k]-p[k])/(b[0]-p[0])+h2*b[k]+h3*dz*(q[k]-a[k])/(q[0]-a[0]) for k in range(1,4))
    return PROFILE[-1][1:]
def smile_z(x):
    return 1.482+.006*(x/.043)**2+.0015*x/.043

def face_y(x,z):
    rx,ry,cy=face_dims(z)
    surface=cy-ry*max(0,1-(x/rx)**2)**.46
    # Continuous cheek planes, philtrum, nose bridge and small upturned tip.
    # A continuous bridge / rounded tip / underside silhouette, rather than
    # overlapping ball-shaped bumps. Narrow bridge widens into soft alar wings.
    levels=[(1.493,0),(1.501,.002),(1.511,.006),(1.519,.012),(1.529,.0185),
            (1.539,.018),(1.555,.013),(1.578,.007),(1.602,0)]
    projection=0
    for i,((za,va),(zb,vb)) in enumerate(zip(levels,levels[1:])):
        if za<=z<=zb:
            zp,vp=levels[max(0,i-1)];zn,vn=levels[min(len(levels)-1,i+2)]
            t=(z-za)/(zb-za);dz=zb-za
            ma=0 if i==0 else (vb-vp)/(zb-zp)
            mb=0 if i==len(levels)-2 else (vn-va)/(zn-za)
            projection=max(0,(2*t**3-3*t*t+1)*va+(t**3-2*t*t+t)*dz*ma+(-2*t**3+3*t*t)*vb+(t**3-t*t)*dz*mb);break
    width=.012+.008*exp(-((z-1.527)/.016)**2)
    nose=projection*exp(-(x/width)**2)
    nose+=.003*exp(-((abs(x)-.015)/.008)**2-((z-1.516)/.007)**2)
    cheeks=.008*exp(-((abs(x)-.108)/.043)**2-((z-1.525)/.035)**2)
    socket=.009*exp(-((abs(x)-.076)/.049)**4-((z-1.583)/.032)**4)
    brow=.003*exp(-((abs(x)-.082)/.052)**4-((z-1.625)/.019)**2)
    philtrum=.005*exp(-(x/.019)**2-((z-1.501)/.018)**2)
    muzzle=.012*exp(-(x/.048)**2-((z-1.490)/.033)**2)
    lowerface=.003*exp(-(x/.045)**4-((z-1.452)/.030)**4)
    chin=.003*exp(-(x/.039)**2-((z-1.428)/.022)**2)
    fade=exp(-(abs(x)/.041)**6);seam=smile_z(x)
    lips=fade*(.003*exp(-((z-seam-.003)/.003)**2)+.004*exp(-((z-seam+.005)/.0045)**2))
    crease=.0018*fade*exp(-((z-seam)/.0016)**2)
    return surface-nose-cheeks-brow-philtrum-muzzle-lowerface-chin-lips+socket+crease

faceMat=material('Face skin with blush',(.72,.395,.235),.67)
principled=faceMat.node_tree.nodes.get('Principled BSDF')
principled.inputs['Specular IOR Level'].default_value=.26
vc=faceMat.node_tree.nodes.new('ShaderNodeVertexColor');vc.layer_name='FaceTint'
faceMat.node_tree.links.new(vc.outputs['Color'],principled.inputs['Base Color'])
def face_tint(x,z,front=True):
    color=[.73,.405,.255]
    if front:
        blush=.27*exp(-((abs(x)-.112)/.044)**2-((z-1.526)/.024)**2)
        blush+=.12*exp(-(x/.025)**2-((z-1.519)/.016)**2)
        warm=(.78,.25,.22);color=[color[k]*(1-blush)+warm[k]*blush for k in range(3)]
        # Skin-coloured sculpted lips, a soft gradient rather than a painted stripe.
        lipmask=.85*exp(-(abs(x)/.039)**6-((z-smile_z(x))/.007)**2)
        rose=(.60,.20,.19) if z>smile_z(x) else (.70,.29,.26);color=[color[k]*(1-lipmask)+rose[k]*lipmask for k in range(3)]
        nostril=.14*exp(-((abs(x)-.013)/.004)**2-((z-1.514)/.0025)**2)
        color=[v*(1-nostril) for v in color]
    return (*color,1)

vs=[];fs=[];tints=[];NZ=192;NA=192
for j in range(NZ+1):
    z=PROFILE[0][0]+(PROFILE[-1][0]-PROFILE[0][0])*j/NZ
    rx,ry,cy=face_dims(z)
    for i in range(NA):
        a=2*pi*i/NA;x=rx*cos(a);front=sin(a)<0
        y=face_y(x,z) if front else cy+ry*sin(a);vs.append((x,y,z))
        tints.append(face_tint(x,z,front))
for j in range(NZ):
    for i in range(NA):
        a=j*NA+i;b=j*NA+(i+1)%NA;fs.append((a,b,b+NA,a+NA))
fs.extend([tuple(range(NA-1,-1,-1)),tuple(NZ*NA+i for i in range(NA))])
head=mesh('Soft cheeked continuous face',vs,fs,faceMat,1)
att=head.data.color_attributes.new(name='FaceTint',type='FLOAT_COLOR',domain='POINT')
for item,color in zip(att.data,tints):item.color=color
for s in [-1,1]:
    uv('Ear',(s*.176,.005,1.542),(.023,.021,.040),skin,24,16)
    uv('Ear inner fold',(s*.187,-.011,1.543),(.012,.005,.023),earmat,24,16)
    tube('Ear helix',[(s*.191,-.015,1.518),(s*.200,-.013,1.538),(s*.192,-.012,1.564),(s*.176,-.016,1.558)],.0025,skin)

EX=.076;EZ=1.581;EW=.0485
UP=.028;LOW=.020;TILT=.14
def eye_bounds(s,x):
    u=max(-1,min(1,(x-s*EX)/EW));arch=max(0,1-u*u)**.68
    tilt=TILT*(x-s*EX)*s
    return EZ+tilt-LOW*arch,EZ+tilt+UP*arch

def eye_surface(s,x,z):
    u=(x-s*EX)/EW;v=(z-EZ-TILT*(x-s*EX)*s)/UP
    # A quiet convex cornea embedded in the socket, not a sphere pasted onto it.
    return face_y(x,z)-.0018-.004*max(0,1-u*u-v*v)
def eye_outline(s,a,r=1):
    u=cos(a);x=s*EX+EW*u*r
    h=UP if sin(a)>=0 else LOW
    arch=(max(0,1-u*u)**.68)*(1 if sin(a)>=0 else -1)
    z=EZ+h*arch*r+TILT*(x-s*EX)*s
    return x,eye_surface(s,x,z),z

eyeWhite=material('Warm eye white',(.79,.82,.72),.36)
lidMat=faceMat.copy();lidMat.name='Warm sculpted lids'
lashMat=material('Soft umber lashes',(.025,.012,.008),.58)
creaseMat=material('Warm lid crease',(.51,.265,.16),.72)
smileMat=material('Warm smile crease',(.38,.145,.12),.72)
irisMat=material('Emerald iris gradient',(.08,.23,.085),.36)
v=irisMat.node_tree.nodes.new('ShaderNodeVertexColor');v.layer_name='IrisTint'
irisMat.node_tree.links.new(v.outputs['Color'],irisMat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])

def disc(name,s,cx,cz,rx,rz,mat,offset,color_fn=None):
    N=64;NR=12;verts=[];faces=[];colors=[]
    for j in range(NR+1):
        r=j/NR
        for i in range(N):
            a=2*pi*i/N;x=cx+rx*r*cos(a);z=cz+rz*r*sin(a)
            low,high=eye_bounds(s,x);z=max(low+.0005,min(high-.0008,z))
            verts.append((x,eye_surface(s,x,z)-offset,z))
            if color_fn:colors.append((*color_fn(r,a),1))
    for j in range(NR):
        for i in range(N):
            a=j*N+i;b=j*N+(i+1)%N;faces.append((a,a+N,b+N,b))
    o=mesh(name,verts,faces,mat)
    if color_fn:
        att=o.data.color_attributes.new(name='IrisTint',type='FLOAT_COLOR',domain='POINT')
        for item,color in zip(att.data,colors):item.color=color
    return o

def iris_color(r,a):
    edge=max(0,min(1,(r-.82)/.18))
    light=.84+.20*(-sin(a))+.04*sin(a*23+2*r)*r
    base=(.075*light,.25*light,.095*light);dark=(.012,.045,.023)
    gold=.12*exp(-((r-.48)/.12)**2)
    return tuple((base[k]*(1-gold)+(.27,.30,.07)[k]*gold)*(1-edge)+dark[k]*edge for k in range(3))

for s in [-1,1]:
    verts=[(s*EX,eye_surface(s,s*EX,EZ),EZ)];faces=[];N=64;NR=14
    for j in range(1,NR+1):
        for i in range(N):verts.append(eye_outline(s,2*pi*i/N,j/NR))
    for i in range(N):faces.append((0,1+i,1+(i+1)%N))
    for j in range(NR-1):
        for i in range(N):
            a=1+j*N+i;b=1+j*N+(i+1)%N;faces.append((a,a+N,b+N,b))
    mesh('Inset almond eye white',verts,faces,eyeWhite)
    cx=s*EX-.003*s;cz=EZ+.001
    disc('Large emerald iris',s,cx,cz,.0285,.033,irisMat,.0006,iris_color)
    disc('Soft dark pupil',s,cx,cz,.0105,.014,black,.0013)
    disc('Main soft eye highlight',s,cx-.007,EZ+.011,.004,.0045,glint,.0019)
    disc('Tiny lower eye highlight',s,cx+.006,EZ-.009,.0013,.0016,glint,.0019)
    # Thick skin bands form upper/lower lids and blend back into the socket.
    for upper in [True,False]:
        vv=[];ff=[]
        for i in range(33):
            a=(0 if upper else pi)+pi*i/32;x,y,z=eye_outline(s,a);fade=sin(pi*i/32)**.55
            for j in range(5):
                t=j/4;zz=z+(1 if upper else -1)*(.008 if upper else .003)*fade*t
                yy=face_y(x,zz)+.00025*t*t-.0015*(1-t)-(.003 if upper else .0004)*sin(pi*t)*fade
                if j==0:yy=y-.0003
                vv.append((x,yy,zz))
        for i in range(32):
            for j in range(4):
                a=i*5+j;ff.append((a,a+5,a+6,a+1))
        lid=mesh('Sculpted upper eyelid' if upper else 'Sculpted lower eyelid',vv,ff,lidMat,1)
        tint=lid.data.color_attributes.new(name='FaceTint',type='FLOAT_COLOR',domain='POINT')
        for item,(x,y,z) in zip(tint.data,vv):item.color=face_tint(x,z)
    upper=[];radii=[]
    for i in range(33):
        a=pi*i/32;x,y,z=eye_outline(s,a);upper.append((x,y-.0007,z));radii.append(.12+.88*sin(pi*i/32)**.4)
    tube('Defined upper lid',upper,.0019,lashMat,radii)
    x,y,z=eye_outline(s,0 if s>0 else pi)
    tube('Lifted outer lash',[(x-s*.006,y-.001,z),(x+s*.008,face_y(x+s*.008,z+.008)-.002,z+.008)],.0026,lashMat,[1,.03])
    xzs=[(s*.031,1.624),(s*.061,1.638),(s*.095,1.642),(s*.128,1.632)]
    tube('Confident soft eyebrow',[(x,face_y(x,z)-.004,z) for x,z in xzs],.0058,hair,[.4,1,.85,.06])
    # Subtle upper crease, kept in skin tones so it reads as volume not eyeliner.
    pts=[]
    for i in range(17):
        a=.28+(pi-.56)*i/16;x,y,z=eye_outline(s,a);z+=.009;pts.append((x,face_y(x,z)-.0004,z))
    tube('Upper lid crease',pts,.0007,creaseMat,[.05]+[.5]*15+[.05])

# Short central mouth crease; the continuous lip sculpt carries the corners.
pts=[];rr=[]
for i in range(33):
    x=-.042+.084*i/32;z=smile_z(x);pts.append((x,face_y(x,z)-.0017,z));rr.append(.08+.92*sin(pi*i/32)**.6)
tube('Gentle asymmetric smile',pts,.00065,smileMat,rr)
