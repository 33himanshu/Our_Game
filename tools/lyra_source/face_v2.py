"""Integrated face surfaces; executed by build_model.py with its mesh helpers."""
from math import exp, sqrt

PROFILE=[(1.365,.025,.036,-.020),(1.383,.072,.068,-.014),
         (1.410,.112,.098,-.003),(1.451,.151,.129,.002),
         (1.493,.177,.149,.004),(1.535,.188,.158,.006),
         (1.580,.188,.160,.008),(1.650,.184,.158,.010),
         (1.715,.159,.140,.014),(1.766,.114,.107,.016),
         (1.795,.045,.046,.017),(1.801,.003,.003,.017)]
def face_dims(z):
    for i,(a,b) in enumerate(zip(PROFILE,PROFILE[1:])):
        if z<=b[0]:
            t=max(0,min(1,(z-a[0])/(b[0]-a[0])))
            p=PROFILE[max(0,i-1)];q=PROFILE[min(len(PROFILE)-1,i+2)]
            dz=b[0]-a[0]
            h0=2*t**3-3*t*t+1;h1=t**3-2*t*t+t
            h2=-2*t**3+3*t*t;h3=t**3-t*t
            return tuple(h0*a[k]+h1*dz*(b[k]-p[k])/(b[0]-p[0])+h2*b[k]+h3*dz*(q[k]-a[k])/(q[0]-a[0]) for k in range(1,4))
    return PROFILE[-1][1:]

def face_y(x,z):
    rx,ry,cy=face_dims(z)
    surface=cy-ry*max(0,1-(x/rx)**2)**.43
    # The nose, cheeks and mouth are continuous parts of the head surface.
    nose=.020*exp(-(x/.019)**2-((z-1.515)/.014)**2)
    nose+=.009*exp(-(x/.012)**2-((z-1.539)/.026)**2)
    cheek=.007*exp(-((abs(x)-.105)/.048)**2-((z-1.505)/.033)**2)
    muzzle=.005*exp(-(x/.045)**2-((z-1.464)/.022)**2)
    socket=.0025*exp(-((abs(x)-.074)/.050)**4-((z-1.571)/.033)**4)
    return surface-nose-cheek-muzzle+socket

faceMat=material('Face skin with blush',(.72,.395,.235),.63)
vc=faceMat.node_tree.nodes.new('ShaderNodeVertexColor');vc.layer_name='FaceTint'
faceMat.node_tree.links.new(vc.outputs['Color'],faceMat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
vs=[];fs=[];tints=[];NZ=112;NA=128
for j in range(NZ+1):
    z=PROFILE[0][0]+(PROFILE[-1][0]-PROFILE[0][0])*j/NZ
    rx,ry,cy=face_dims(z)
    for i in range(NA):
        a=2*pi*i/NA;x=rx*cos(a);front=sin(a)<0
        y=face_y(x,z) if front else cy+ry*sin(a)
        vs.append((x,y,z))
        blush=.20*exp(-((abs(x)-.105)/.040)**2-((z-1.516)/.022)**2) if front else 0
        blush+=.08*exp(-(x/.024)**2-((z-1.514)/.017)**2) if front else 0
        base=(.75,.425,.268);warm=(.80,.29,.205)
        tints.append(tuple(base[k]*(1-blush)+warm[k]*blush for k in range(3))+(1,))
for j in range(NZ):
    for i in range(NA):
        a=j*NA+i;b=j*NA+(i+1)%NA;fs.append((a,b,b+NA,a+NA))
fs.extend([tuple(range(NA-1,-1,-1)),tuple(NZ*NA+i for i in range(NA))])
head=mesh('Soft cheeked continuous face',vs,fs,faceMat,1)
att=head.data.color_attributes.new(name='FaceTint',type='FLOAT_COLOR',domain='POINT')
for item,color in zip(att.data,tints):item.color=color
for s in [-1,1]:
    uv('Ear',(s*.181,.005,1.524),(.027,.023,.047),skin,24,16)
    uv('Ear inner fold',(s*.192,-.013,1.525),(.014,.007,.028),earmat,24,16)
    tube('Ear helix',[(s*.195,-.017,1.496),(s*.208,-.015,1.52),(s*.198,-.014,1.551),(s*.18,-.018,1.54)],.005,skin)

EX=.073;EZ=1.574;EW=.059
def eye_bounds(s,x):
    u=max(-1,min(1,(x-s*EX)/EW))
    arch=sqrt(max(0,1-u*u))*(1-.18*abs(u))
    tilt=.10*(x-s*EX)*s
    return EZ+tilt-.024*arch,EZ+tilt+.031*arch
def eye_surface(s,x,z):
    u=(x-s*EX)/EW;v=(z-EZ-.10*(x-s*EX)*s)/.031
    return face_y(x,z)-.0015-.004*max(0,1-u*u-v*v)
def eye_outline(s,a,r=1):
    x=s*EX+EW*cos(a)*r
    h=.031 if sin(a)>=0 else .024
    z=EZ+h*sin(a)*(1-.18*abs(cos(a)))*r+.10*(x-s*EX)*s
    return x,eye_surface(s,x,z),z

irisMat=material('Emerald iris gradient',(.12,.24,.042),.38)
v=irisMat.node_tree.nodes.new('ShaderNodeVertexColor');v.layer_name='IrisTint'
irisMat.node_tree.links.new(v.outputs['Color'],irisMat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])

def disc(name,s,cx,cz,rx,rz,mat,offset,color_fn=None):
    N=64;NR=10;verts=[];faces=[];colors=[]
    for j in range(NR+1):
        r=j/NR
        for i in range(N):
            a=2*pi*i/N;x=cx+rx*r*cos(a);z=cz+rz*r*sin(a)
            low,high=eye_bounds(s,x);z=max(low+.0003,min(high-.0003,z))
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
    # Quiet tonal variation, avoiding the old camera-lens-like radial spokes.
    edge=max(0,min(1,(r-.83)/.17))
    light=.86+.12*(-sin(a))+.025*sin(a*19)*r
    base=(.12*light,.26*light,.052*light)
    dark=(.018,.048,.010)
    return tuple(base[k]*(1-edge)+dark[k]*edge for k in range(3))

for s in [-1,1]:
    verts=[(s*EX,eye_surface(s,s*EX,EZ),EZ)];faces=[];N=64;NR=12
    for j in range(1,NR+1):
        for i in range(N):verts.append(eye_outline(s,2*pi*i/N,j/NR))
    for i in range(N):faces.append((0,1+i,1+(i+1)%N))
    for j in range(NR-1):
        for i in range(N):
            a=1+j*N+i;b=1+j*N+(i+1)%N;faces.append((a,a+N,b+N,b))
    mesh('Inset almond eye white',verts,faces,white)
    disc('Large emerald iris',s,s*EX-.001*s,EZ+.001,.0295,.0305,irisMat,.0008,iris_color)
    disc('Soft dark pupil',s,s*EX-.001*s,EZ+.001,.0145,.019,black,.0015)
    disc('Main soft eye highlight',s,s*EX-.010,EZ+.013,.0052,.0062,glint,.0022)
    disc('Tiny lower eye highlight',s,s*EX+.008,EZ-.009,.0018,.0022,glint,.0022)
    upper=[]
    for i in range(25):
        a=pi*i/24;x,y,z=eye_outline(s,a)
        upper.append((x,y-.0015,z))
    tube('Defined upper lid',upper,.0028,black,[.2]+[1]*23+[.2])
    lower=[]
    for i in range(25):
        x,y,z=eye_outline(s,pi+pi*i/24);lower.append((x,y-.0005,z))
    tube('Soft lower lid',lower,.0017,skin,[.1]+[1]*23+[.1])
    x,y,z=eye_outline(s,0 if s>0 else pi)
    tube('Short lifted outer lash',[(x-s*.004,y-.001,z+.002),(x+s*.010,face_y(x+s*.010,z+.008)-.002,z+.008)],.0024,black,[1,.03])
    # More relaxed than a high arch; the inner end sits slightly lower.
    xzs=[(s*.030,1.621),(s*.061,1.635),(s*.098,1.636),(s*.128,1.626)]
    tube('Confident soft eyebrow',[(x,face_y(x,z)-.003,z) for x,z in xzs],.0065,hair,[.25,1,.85,.08])

# The small button nose is part of the head; lighting describes its form.

smileMat=material('Warm smile crease',(.30,.105,.070),.7)
def smile_z(x):return 1.465+.009*(x/.039)**2+.0012*x/.039
for upper in [True,False]:
    vs=[];fs=[]
    for i in range(41):
        x=-.039+.078*i/40;u=x/.039;fade=max(0,1-u*u)
        seam=smile_z(x)
        for j in range(5):
            t=j/4
            thickness=(.0035+.0018*exp(-((abs(x)-.010)/.008)**2)) if upper else .006
            z=seam+(1 if upper else -1)*thickness*fade*t
            y=face_y(x,z)-.0009-.0015*sin(pi*t)*fade
            vs.append((x,y,z))
    for i in range(40):
        for j in range(4):
            a=i*5+j;fs.append((a,a+5,a+6,a+1) if upper else (a,a+1,a+6,a+5))
    mesh('Soft upper lip' if upper else 'Soft lower lip',vs,fs,lip if upper else lipLight)
pts=[]
for i in range(25):
    x=-.039+.078*i/24;z=smile_z(x);pts.append((x,face_y(x,z)-.0017,z))
tube('Gentle confident smile',pts,.0009,smileMat,[.05]+[1]*23+[.05])
