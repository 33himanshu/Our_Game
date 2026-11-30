"""Rig the approved adventurer v2 for the game's existing Mixamo delta clips.
Blender --background --python tools/rig_lyra.py -- /path/adventurer-mobile.glb
Outputs models/lyra.glb, metadata, validation, portrait and an actual posed render.
"""
import bpy,sys,math,json,struct
from pathlib import Path
from mathutils import Vector,Quaternion,Matrix
ROOT=Path(__file__).resolve().parents[1]
SRC=Path(sys.argv[sys.argv.index('--')+1])
OUT=ROOT/'models'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(SRC))
meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
for o in meshes:
 bpy.context.view_layer.objects.active=o;o.select_set(True)
 bpy.ops.object.transform_apply(location=True,rotation=True,scale=True);o.select_set(False)
# Rest joints in the approved mesh's Z-up / -Y-forward coordinates.
joints={
 'Hips':((0,0,.78),(0,0,.91),None),
 'Spine':((0,0,.91),(0,0,1.055),'Hips'),
 'Spine1':((0,0,1.055),(0,0,1.19),'Spine'),
 'Spine2':((0,0,1.19),(0,0,1.30),'Spine1'),
 'Neck':((0,0,1.30),(0,0,1.40),'Spine2'),
 'Head':((0,0,1.40),(0,0,1.78),'Neck')}
for sd,s in [('Left',1),('Right',-1)]:
 joints.update({sd+'Shoulder':((s*.045,0,1.255),(s*.19,0,1.255),'Spine2'),sd+'Arm':((s*.19,0,1.255),(s*.44,0,1.255),sd+'Shoulder'),sd+'ForeArm':((s*.44,0,1.255),(s*.72,0,1.255),sd+'Arm'),sd+'Hand':((s*.72,0,1.255),(s*.89,0,1.255),sd+'ForeArm'),sd+'UpLeg':((s*.085,0,.78),(s*.112,0,.49),'Hips'),sd+'Leg':((s*.112,0,.49),(s*.117,0,.105),sd+'UpLeg'),sd+'Foot':((s*.117,0,.105),(s*.117,-.10,.055),sd+'Leg'),sd+'ToeBase':((s*.117,-.10,.055),(s*.117,-.175,.055),sd+'Foot')})
armdata=bpy.data.armatures.new('LyraMixamoRig');arm=bpy.data.objects.new('LyraRig',armdata);bpy.context.collection.objects.link(arm);bpy.context.view_layer.objects.active=arm;arm.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
for name,(h,t,par) in joints.items():
 b=armdata.edit_bones.new('mixamorig:'+name);b.head=h;b.tail=t
 if par:b.parent=armdata.edit_bones['mixamorig:'+par]
 b.use_connect=False
b=armdata.edit_bones.new('LyraSwordTip');b.head=(-.79,-.56,1.235);b.tail=(-.79,-.585,1.235);b.parent=armdata.edit_bones['mixamorig:RightHand'];b.use_deform=False
bpy.ops.object.mode_set(mode='OBJECT');arm.select_set(False)
def smooth(a,b,x):
 t=max(0,min(1,(x-a)/(b-a)));return t*t*(3-2*t)
def blend(a,b,t):return {a:1-t,b:t}
def torso(z):
 if z<.91:return blend('Hips','Spine',smooth(.80,.96,z))
 if z<1.09:return blend('Spine','Spine1',smooth(.95,1.10,z))
 return blend('Spine1','Spine2',smooth(1.10,1.23,z))
def weights(o,v):
 x,y,z=v;ax=abs(x);sd='Left' if x>=0 else 'Right';name=o.name.lower()
 # Cape/cowl/seams never inherit arm weights even where they overlap shoulders.
 if 'ivory' in name or 'scarf' in name:
  return blend('Hips','Spine2',.70+.30*smooth(.74,1.28,z)) if y>.065 else {'Spine2':1}
 if 'hair' in name or 'strand' in name:
  return blend('Spine2','Head',smooth(1.22,1.43,z))
 if z>1.39:return {'Head':1}
 if z>1.30 and ax<.13:return blend('Neck','Head',smooth(1.31,1.41,z))
 if ax>.185 and z>1.165:
  if ax<.24:return blend(sd+'Shoulder',sd+'Arm',smooth(.18,.25,ax))
  if ax<.49:return blend(sd+'Arm',sd+'ForeArm',smooth(.397,.483,ax))
  return blend(sd+'ForeArm',sd+'Hand',smooth(.688,.757,ax))
 if z<.81:
  if z>.70:return blend(sd+'UpLeg','Hips',smooth(.70,.82,z))
  if z>.37:return blend(sd+'Leg',sd+'UpLeg',smooth(.43,.55,z))
  if z>.08:return blend(sd+'Foot',sd+'Leg',smooth(.09,.16,z))
  return blend(sd+'Foot',sd+'ToeBase',smooth(.075,.145,-y))
 if z>1.26:return blend('Spine2','Neck',smooth(1.27,1.34,z))
 return torso(z)
for o in meshes:
 groups={n:o.vertex_groups.new(name='mixamorig:'+n) for n in joints}
 for v in o.data.vertices:
  w=weights(o,v.co)
  for n,k in w.items():
   if k>1e-7:groups[n].add([v.index],k,'REPLACE')
 # Curl only the sword hand's open finger ends around its grip, leaving face intact.
 for v in o.data.vertices:
  x,y,z=v.co
  if x<-.80 and 1.215<z<1.285:
   d=min(.105,-x-.80);a=d/.105*2.45
   v.co.x=-.80-.039*math.sin(a);v.co.z=z-.039*(1-math.cos(a))
 mod=o.modifiers.new('Lyra skin','ARMATURE');mod.object=arm;o.parent=arm

def mat(n,col,metal=0,rough=.45,emit=0):
 m=bpy.data.materials.new(n);m.diffuse_color=(*col,1);m.use_nodes=True;b=m.node_tree.nodes.get('Principled BSDF');b.inputs['Base Color'].default_value=(*col,1);b.inputs['Metallic'].default_value=metal;b.inputs['Roughness'].default_value=rough
 if emit:b.inputs['Emission Color'].default_value=(*col,1);b.inputs['Emission Strength'].default_value=emit
 return m
steel=mat('Lyra moonsteel',(.49,.68,.72),.82,.27);gold=mat('Lyra bronze guard',(.39,.23,.075),.76,.35);leather=mat('Lyra sword leather',(.065,.034,.019),0,.75);rune=mat('Lyra emerald rune',(.11,.7,.35),.2,.25,.8)
def skinweapon(o,m):
 o.data.materials.append(m);g=o.vertex_groups.new(name='mixamorig:RightHand');g.add(list(range(len(o.data.vertices))),1,'REPLACE');mod=o.modifiers.new('Right-hand binding','ARMATURE');mod.object=arm;o.parent=arm;meshes.append(o);return o
# Diamond-section leaf blade, short enough to read well on a phone.
verts=[(-.79+dx,y,1.235+dz) for y,w in [(-.09,.034),(-.38,.027)] for dx,dz in [(-w,0),(0,.008),(w,0),(0,-.008)]]+[(-.79,-.56,1.235)]
faces=[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]+[(i+4,(i+1)%4+4,8) for i in range(4)]+[(3,2,1,0)]
me=bpy.data.meshes.new('LyraSwordBlade');me.from_pydata(verts,[],faces);o=bpy.data.objects.new('LyraSwordBlade',me);bpy.context.collection.objects.link(o);skinweapon(o,steel)
def cube(n,loc,scale,m):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=n;o.scale=scale;bpy.ops.object.transform_apply(location=True,rotation=True,scale=True);skinweapon(o,m);return o
cube('LyraSwordGuard',(-.79,-.077,1.235),(.155,.021,.025),gold)
cube('LyraSwordGrip',(-.79,-.005,1.235),(.025,.12,.026),leather)
cube('LyraSwordPommel',(-.79,.06,1.235),(.038,.022,.038),gold)
cube('LyraSwordRune',(-.79,-.22,1.244),(.009,.16,.003),rune)
for o in meshes:
 for p in o.data.polygons:p.use_smooth=True
# Validate authoring weights before export; all source material/color layers preserved.
report={'source':SRC.name,'bones':list(joints),'vertices':sum(len(o.data.vertices) for o in meshes),'triangles':sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in meshes),'zero_weight_vertices':0,'max_weight_error':0,'cape_arm_weight_vertices':0,'color_meshes':[]}
for o in meshes:
 if o.data.color_attributes:report['color_meshes'].append(o.name)
 for v in o.data.vertices:
  total=sum(g.weight for g in v.groups);report['zero_weight_vertices']+=int(total==0);report['max_weight_error']=max(report['max_weight_error'],abs(total-1))
  if 'ivory' in o.name.lower() or 'scarf' in o.name.lower():report['cape_arm_weight_vertices']+=int(any('Arm' in o.vertex_groups[g.group].name or 'Hand' in o.vertex_groups[g.group].name for g in v.groups))
assert report['zero_weight_vertices']==0 and report['max_weight_error']<1e-5 and report['cape_arm_weight_vertices']==0
bpy.ops.object.select_all(action='DESELECT');arm.select_set(True)
for o in meshes:o.select_set(True)
bpy.context.view_layer.objects.active=arm
bpy.ops.export_scene.gltf(filepath=str(OUT/'lyra.glb'),export_format='GLB',use_selection=True,export_animations=False,export_skins=True,export_yup=True,export_draco_mesh_compression_enable=True,export_draco_mesh_compression_level=6,export_draco_position_quantization=14,export_draco_color_quantization=10)
raw=(OUT/'lyra.glb').read_bytes();n=struct.unpack_from('<I',raw,12)[0];gltf=json.loads(raw[20:20+n]);report['bytes']=len(raw);report['exported_skins']=len(gltf.get('skins',[]));report['color_primitives']=sum('COLOR_0' in p['attributes'] for m in gltf['meshes'] for p in m['primitives']);report['materials']=len(gltf['materials']);assert report['color_primitives']>=2
metadata={'src':'models/lyra.glb','portrait':'models/lyra-portrait.png','own':True,'full':True,'preserveMaterials':True,'nativeFace':True,'swordTip':'LyraSwordTip','swordBone':'RightHand','height':1.8276,'hipHeight':.78,'animationScale':.75,'swordRestGrip':[-.79,1.235,0],'swordRestTip':[-.79,1.235,.56],'notes':'Mixamo-named custom rig; no independent cloth/finger simulation; cape follows torso only. Rest coordinates use game Y-up/+Z-forward axes.'}
(OUT/'lyra-meta.json').write_text(json.dumps(metadata,indent=2));(OUT/'lyra-validation.json').write_text(json.dumps(report,indent=2))
# Independently decode the exported GLB, then render that decoded mesh.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(OUT/'lyra.glb'))
arm=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
meshes=[o for o in bpy.context.scene.objects if o.type=='MESH' and any(m.type=='ARMATURE' for m in o.modifiers)]
assert all('mixamorig:'+n in arm.data.bones for n in joints)
assert 'LyraSwordTip' in arm.data.bones
report['reimport']={'meshes':len(meshes),'bones':len(arm.data.bones),'finite':all(math.isfinite(c) for o in meshes for v in o.data.vertices for c in v.co),'unweighted':sum(not v.groups for o in meshes for v in o.data.vertices),'color_meshes':[o.name for o in meshes if o.data.color_attributes]}
print('REIMPORT', report['reimport'],flush=True)
assert report['reimport']['finite'] and report['reimport']['unweighted']==0 and len(report['reimport']['color_meshes'])>=2
(OUT/'lyra-validation.json').write_text(json.dumps(report,indent=2))
# Studio renders of the exported asset's actual geometry and retained materials.
scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=24;scene.cycles.use_denoising=True
scene.world=bpy.data.worlds.new('Lyra studio world');scene.world.color=(.12,.12,.12);scene.render.image_settings.file_format='PNG';scene.view_settings.view_transform='AgX'
def area(name,loc,power,size):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=name;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector((0,0,1))-o.location).to_track_quat('-Z','Y').to_euler()
area('Key',(-3,-4,5),480,4);area('Fill',(3,-2,2.7),220,3);area('Rim',(1,3,4),550,3)
bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO'
def render(file,loc,target,size,res):
 cam.location=loc;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=size;scene.render.resolution_x=res;scene.render.resolution_y=res;scene.render.resolution_percentage=100;scene.render.filepath=str(OUT/file);bpy.ops.render.render(write_still=True)
scene.render.film_transparent=True
render('lyra-portrait.png',(0,-4,1.68),(0,-.015,1.49),.74,512)
# Apply the real authored stance's world-space deltas to this skeleton for proof.
data=json.loads((ROOT/'anim.js').read_text().split('=',1)[1].strip().rstrip(';'));clip=data['clips']['stance'];C=Quaternion((1,0,0),math.pi/2);targets={}
for i,n in enumerate(data['bones']):
 q=clip['q'][i*4:i*4+4];delta=C@Quaternion((q[3],q[0],q[1],q[2]))@C.inverted();rest=arm.data.bones['mixamorig:'+n].matrix_local.to_quaternion();targets[n]=delta@rest
for n,(h,t,par) in joints.items():
 pb=arm.pose.bones['mixamorig:'+n];rest=arm.data.bones[pb.name].matrix_local.to_quaternion();parRest=arm.data.bones['mixamorig:'+par].matrix_local.to_quaternion() if par else Quaternion();restLocal=parRest.inverted()@rest;parentTarget=targets[par] if par else Quaternion();desiredLocal=parentTarget.inverted()@targets[n];pb.rotation_mode='QUATERNION';pb.rotation_quaternion=restLocal.inverted()@desiredLocal
bpy.context.view_layer.update();scene.render.film_transparent=False
render('lyra-posed.png',(3,-6,2.5),(0,0,1.0),2.3,900)
print('LYRA_VALIDATED',json.dumps(report),flush=True)
