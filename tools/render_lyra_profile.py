"""Render both side profiles and a three-quarter view of the exported game GLB.
Blender --background --python tools/render_lyra_profile.py -- /tmp/lyra-profile
"""
import bpy,sys
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1];OUT=Path(sys.argv[sys.argv.index('--')+1]) if '--' in sys.argv else ROOT/'models/profile-review';OUT.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(ROOT/'models/lyra.glb'))
s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.samples=20;s.cycles.use_denoising=True;s.world=bpy.data.worlds.new('Studio');s.world.color=(.18,.18,.18);s.view_settings.view_transform='AgX'
for loc,power in [((-3,-4,5),450),((3,-2,3),300),((0,3,4),350)]:
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=power;o.data.size=4;o.rotation_euler=(Vector((0,0,1.55))-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add();c=bpy.context.object;s.camera=c;c.data.type='ORTHO';c.data.ortho_scale=.62;s.render.resolution_x=700;s.render.resolution_y=800;s.render.resolution_percentage=100
for name,loc in [('side-right',(4,-.02,1.58)),('side-left',(-4,-.02,1.58)),('angle',(3,-4,1.58)),('front',(0,-4,1.58))]:
 c.location=loc;c.rotation_euler=(Vector((0,0,1.58))-c.location).to_track_quat('-Z','Y').to_euler();s.render.filepath=str(OUT/(name+'.png'));bpy.ops.render.render(write_still=True)
