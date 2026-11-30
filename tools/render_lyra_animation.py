"""Render exported authored clips on Lyra's actual rig, without modifying the asset.
Blender --background --python tools/render_lyra_animation.py -- /tmp/lyra-authored-frames
"""
import bpy,json,sys,math
from pathlib import Path
from mathutils import Vector,Quaternion
ROOT=Path(__file__).resolve().parents[1];OUT=Path(sys.argv[sys.argv.index('--')+1]);OUT.mkdir(exist_ok=True,parents=True)
s=(ROOT/'anim_lyra.js').read_text();clips=json.loads(s.split('Object.assign(window.ANIM.clips,',1)[1].split(');\nwindow.LYRA_ANIM_META',1)[0]);bones=json.loads((ROOT/'anim.js').read_text().split('=',1)[1].strip().rstrip(';'))['bones']
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(ROOT/'models/lyra.glb'));arm=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=8;scene.cycles.use_denoising=True;scene.world=bpy.data.worlds.new('Studio');scene.world.color=(.14,.14,.14);scene.render.image_settings.file_format='PNG';scene.view_settings.view_transform='AgX';scene.render.resolution_x=420;scene.render.resolution_y=420;scene.render.resolution_percentage=100
for loc,energy in [((-3,-4,5),500),((3,-2,3),250),((1,3,4),500)]:
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=energy;o.data.shape='DISK';o.data.size=4;o.rotation_euler=(Vector((0,0,1))-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.mesh.primitive_plane_add(size=200);plane=bpy.context.object;plane.location.z=-.012;m=bpy.data.materials.new('Ground');m.diffuse_color=(.08,.1,.13,1);plane.data.materials.append(m)
bpy.ops.object.camera_add(location=(3,-6,2.8));cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=2.8;cam.rotation_euler=(Vector((0,-.10,.85))-cam.location).to_track_quat('-Z','Y').to_euler()
C=Quaternion((1,0,0),math.pi/2);B={n:arm.data.bones['mixamorig:'+n] for n in bones};rest={n:b.matrix_local.to_quaternion() for n,b in B.items()}
def pose(c,t):
 k=min(c['n']-1,round(t*c['fps']));targets={}
 for i,n in enumerate(bones):
  q=c['q'][(k*len(bones)+i)*4:(k*len(bones)+i+1)*4];d=C@Quaternion((q[3],q[0],q[1],q[2]))@C.inverted();targets[n]=d@rest[n]
 for n in bones:
  pb=arm.pose.bones['mixamorig:'+n];par=B[n].parent;pn=par.name.replace('mixamorig:','') if par else None;pr=rest.get(pn,Quaternion());rt=pr.inverted()@rest[n];pt=targets.get(pn,Quaternion());pb.rotation_mode='QUATERNION';pb.rotation_quaternion=rt.inverted()@(pt.inverted()@targets[n]);pb.location=(0,0,0)
 h=Vector(c['h'][k*3:k*3+3]);arm.pose.bones['mixamorig:Hips'].location=rest['Hips'].inverted()@(C@(h*.75));bpy.context.view_layer.update()
seq={'lyra_idle':[0],'lyra_ready':[0],'lyra_slash_a':[0,.13,.2333,.4333,.8,1.4],'lyra_slash_b':[0,.15,.2667,.5333,1.5667],'lyra_slash_c':[0,.3,.65,1,1.4,2],'lyra_dash':[0,.3,.6,1.5667],'lyra_block':[.4],'lyra_finisher':[.4,.8,1.5333]}
for n,ts in seq.items():
 for t in ts:
  pose(clips[n],t);scene.render.filepath=str(OUT/f'{n}-{t:.3f}.png');bpy.ops.render.render(write_still=True)
print('RENDERED',OUT,flush=True)
