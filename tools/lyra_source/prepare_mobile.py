"""Make a reduced mesh and independently reimport both GLB exports for validation."""
import bpy, json, math
from mathutils import Vector
from pathlib import Path
OUT=Path(__file__).resolve().parent
bpy.ops.wm.open_mainfile(filepath=str(OUT/'adventurer.blend'))
col=bpy.data.collections['Adventurer • independent recreation']
budget={
    'Warm porcelain skin':4500,'Face skin with blush':18000,'Midnight undersuit':4000,'Deep olive trousers':2800,
    'Chestnut hair':10500,'Chestnut raised strands':4500,'Deep hair channels':3500,
    'Ivory cape':6000,'Scarf highlights':2800,'Honey saddle leather':5500,
    'Dark leather armor':3200,'Leather edge piping':3500,'Antique bronze':4000,
    'Shadow bronze':3000,'Worn steel fittings':4000,'Boot soles':2200,
    'Warm eye white':1800,'Warm sculpted lids':2500,'Soft umber lashes':1600,
    'Emerald iris gradient':1800,
}
before=0
for o in col.objects:
    tris=sum(len(p.vertices)-2 for p in o.data.polygons);before+=tris
    target=budget.get(o.name,1000)
    if tris>target:
        bpy.context.view_layer.objects.active=o
        m=o.modifiers.new('Mobile polygon reduction','DECIMATE');m.ratio=target/tris
        bpy.ops.object.modifier_apply(modifier=m.name)
bpy.ops.object.select_all(action='DESELECT')
for o in col.objects:o.select_set(True)
bpy.context.view_layer.objects.active=next(iter(col.objects))
bpy.ops.export_scene.gltf(filepath=str(OUT/'adventurer-mobile.glb'),export_format='GLB',use_selection=True,export_animations=False,export_cameras=False,export_lights=False)
scene=bpy.context.scene
scene.render.filepath=str(OUT/'previews'/'mobile-three-quarter.png')
scene.cycles.samples=32
bpy.ops.render.render(write_still=True)
# Inspect the reduced face too: attractive full-resolution renders alone are not enough.
cam=scene.camera;scene.render.resolution_x=900;scene.render.resolution_y=1000
for name,loc,scale in [('mobile-face-side-right',(6,-.03,1.565),.62),('mobile-face-side-left',(-6,-.03,1.565),.62),('mobile-face-front',(0,-6,1.57),.60),('mobile-face-angle',(2.7,-7,1.9),.64)]:
    cam.location=loc;cam.rotation_euler=(Vector((0,0,1.565))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=scale
    scene.render.filepath=str(OUT/'previews'/f'{name}.png');bpy.ops.render.render(write_still=True)
report={}
for filename in ['adventurer.glb','adventurer-mobile.glb']:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(OUT/filename))
    obs=[o for o in bpy.context.scene.objects if o.type=='MESH']
    assert obs, 'No mesh imported'
    assert all(math.isfinite(c) for o in obs for v in o.data.vertices for c in v.co)
    assert all(o.data.materials for o in obs)
    assert not any(o.type in ['CAMERA','LIGHT'] for o in bpy.context.scene.objects)
    coords=[o.matrix_world@v.co for o in obs for v in o.data.vertices]
    report[filename]={
        'bytes':(OUT/filename).stat().st_size,
        'meshes':len(obs),'materials':len(bpy.data.materials),
        'triangles':sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in obs),
        'bounds_min':[min(c[i] for c in coords) for i in range(3)],
        'bounds_max':[max(c[i] for c in coords) for i in range(3)],
        'finite_vertices':True,'rigged':False,'animated':False,
    }
assert report['adventurer-mobile.glb']['triangles']<90000,report
(OUT/'validation.json').write_text(json.dumps(report,indent=2))
print('VALIDATED',json.dumps(report),flush=True)
