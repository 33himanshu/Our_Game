"""Blender-only regression of FBX -> game-space animation conversion.

blender --background --python tools/check_mixamo_conversion.py -- --out-dir /tmp/mixamo-conversion-test

Creates synthetic FBXs with known transforms, not downloaded/artist animations.
Tests the real FBX export/import and converter, including parent-child rotations,
unit scale, bind orientation and both Mixamo bone-prefix conventions. No network,
real Mixamo downloads or game assets are required. Output stays in a temporary
folder unless --out-dir is supplied. Nothing is added to the shipped clip pack.
"""
import argparse
import importlib.util
import json
import math
import sys
import tempfile
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector

ROOT = Path(__file__).resolve().parents[1]
NAMES = ['Hips', 'Spine', 'Spine1', 'Spine2', 'Neck', 'Head',
         'LeftShoulder', 'LeftArm', 'LeftForeArm', 'LeftHand',
         'RightShoulder', 'RightArm', 'RightForeArm', 'RightHand',
         'LeftUpLeg', 'LeftLeg', 'LeftFoot', 'LeftToeBase',
         'RightUpLeg', 'RightLeg', 'RightFoot', 'RightToeBase']
PARENTS = [-1, 0, 1, 2, 3, 4, 3, 6, 7, 8, 3, 10, 11, 12, 0, 14, 15, 16, 0, 18, 19, 20]
HEADS = [(0, 0, 1.04), (0, 0, 1.17), (0, 0, 1.32), (0, 0, 1.46), (0, 0, 1.62), (0, 0, 1.73),
         (.07, 0, 1.53), (.23, 0, 1.53), (.54, 0, 1.53), (.84, 0, 1.53),
         (-.07, 0, 1.53), (-.23, 0, 1.53), (-.54, 0, 1.53), (-.84, 0, 1.53),
         (.12, 0, 1.04), (.12, 0, .57), (.12, 0, .12), (.12, -.14, .06),
         (-.12, 0, 1.04), (-.12, 0, .57), (-.12, 0, .12), (-.12, -.14, .06)]


def make_fixture(path, prefix):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.frame_start, scene.frame_end = 1, 31
    data = bpy.data.armatures.new('SyntheticBindRig')
    arm = bpy.data.objects.new('SyntheticConversionFixture', data)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for i, name in enumerate(NAMES):
        bone = data.edit_bones.new(prefix + name)
        bone.head = HEADS[i]
        child = next((k for k, p in enumerate(PARENTS) if p == i), None)
        bone.tail = HEADS[child] if child is not None else Vector(HEADS[i]) + Vector((0, -.08, .035))
        if PARENTS[i] >= 0:
            bone.parent = data.edit_bones[prefix + NAMES[PARENTS[i]]]
        bone.use_connect = False
        # Nonuniform bone rolls prevent a local-track copier passing by accident.
        bone.roll = .11 * (i % 5)
    bpy.ops.object.mode_set(mode='OBJECT')
    arm.scale = (1.7, 1.7, 1.7)  # FBX unit/object scale must not change normalized motion.
    for bone in arm.pose.bones:
        bone.rotation_mode = 'QUATERNION'
        bone.rotation_quaternion = (1, 0, 0, 0)
        bone.location = (0, 0, 0)
        bone.keyframe_insert('rotation_quaternion', frame=1)
        bone.keyframe_insert('location', frame=1)
    # Known world-space rotation: Blender Z+60 -> game Y+60. Child additionally
    # turns around Blender X+30 -> game X+30, after the parent's world rotation.
    root = arm.pose.bones[prefix + 'Hips']
    rest = root.bone.matrix_local.to_quaternion()
    root.rotation_quaternion = rest.inverted() @ Quaternion((0, 0, 1), math.pi / 3) @ rest
    root.location = rest.inverted() @ Vector((.3, -.4, .2))
    child = arm.pose.bones[prefix + 'RightForeArm']
    rest_child = child.bone.matrix_local.to_quaternion()
    child.rotation_quaternion = rest_child.inverted() @ Quaternion((1, 0, 0), math.pi / 6) @ rest_child
    for bone in arm.pose.bones:
        bone.keyframe_insert('rotation_quaternion', frame=31)
        bone.keyframe_insert('location', frame=31)
    scene.frame_set(1)
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, object_types={'ARMATURE'},
                            add_leaf_bones=False, bake_anim=True, bake_anim_use_all_actions=False,
                            bake_anim_use_nla_strips=False, bake_anim_simplify_factor=0)


def assert_close(actual, expected, label, tolerance=2e-4):
    error = max(abs(a - e) for a, e in zip(actual, expected))
    assert error < tolerance, f'{label}: {list(actual)} != {list(expected)} (error {error})'
    return error


def run(out):
    out.mkdir(parents=True, exist_ok=True)
    fixtures = [('colon', 'mixamorig:'), ('nocolon', 'mixamorig'), ('numbered', 'mixamorig2:')]
    for name, prefix in fixtures:
        make_fixture(out / (name + '.fbx'), prefix)
    spec = importlib.util.spec_from_file_location('tested_mixamo_converter', ROOT / 'tools/export_mixamo_animation.py')
    converter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(converter)
    results = []
    for name, _ in fixtures:
        dest = out / (name + '.json')
        original_argv = sys.argv
        try:
            sys.argv = ['export_mixamo_animation.py', '--', '--input', str(out / (name + '.fbx')),
                        '--name', 'synthetic_fixture', '--output', str(dest),
                        '--source-title', 'SYNTHETIC regression fixture, not an artist animation',
                        '--source-character', 'SyntheticBindRig', '--source-url', 'test-fixture']
            converter.main()
        finally:
            sys.argv = original_argv
        data = json.loads(dest.read_text())
        clip = data['clips']['synthetic_fixture']
        report = json.loads(dest.with_suffix('.report.json').read_text())
        assert data['bones'] == NAMES and clip['n'] == 31 and abs(clip['fps'] - 30) < 1e-5
        assert len(clip['q']) == 31 * 22 * 4 and len(clip['h']) == 31 * 3
        identity_error = max(assert_close(clip['q'][i * 4:i * 4 + 4], [0, 0, 0, 1], 'bind ' + n) for i, n in enumerate(NAMES))
        errors = []
        for bone in ['Hips', 'Spine2', 'LeftHand', 'RightArm', 'RightForeArm', 'RightHand']:
            index = ((clip['n'] - 1) * 22 + NAMES.index(bone)) * 4
            x, y, z, w = clip['q'][index:index + 4]
            q = Quaternion((w, x, y, z))
            # Explicit expected vectors independently test orientation and order.
            forward = (.75, -.5, math.sqrt(3) / 4) if bone in ['RightForeArm', 'RightHand'] else (math.sqrt(3) / 2, 0, .5)
            errors.append(assert_close(q @ Vector((0, 0, 1)), forward, bone + ' forward'))
            errors.append(assert_close(q @ Vector((1, 0, 0)), (.5, 0, -math.sqrt(3) / 2), bone + ' right'))
        assert all(clip['h'][i] == 0 for i in range(len(clip['h'])) if i % 3 != 1), 'Planar root travel was retained'
        assert_close(clip['h'][-3:], [0, .2, 0], 'normalized vertical movement')
        assert_close(report['restPositionsGame']['Hips'], [0, 1.04, 0], 'normalized bind hip height')
        for axis, expected in enumerate([.3, .2, .4]):
            assert_close(report['sourceHipDisplacementBounds'][axis], [0, expected], 'measured source travel')
        assert report['validation']['maxQuaternionNormError'] < 2e-6
        results.append({'prefix': name, 'bindIdentityError': identity_error, 'knownWorldRotationMaxError': max(errors),
                        'normalizedHipHeight': 1.04, 'verticalTravel': clip['h'][-2], 'planarTravelRemoved': True,
                        'hierarchicalRotationVerified': True, 'frames': clip['n']})
    result = {'blender': bpy.app.version_string, 'syntheticOnly': True, 'checks': results}
    (out / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    print('MIXAMO_CONVERSION_TEST_PASS', json.dumps(result), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out-dir', type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if args.out_dir:
        run(args.out_dir.resolve())
    else:
        with tempfile.TemporaryDirectory(prefix='mixamo-conversion-test-') as folder:
            run(Path(folder))


if __name__ == '__main__':
    main()
