"""Convert an authorized Mixamo FBX download into reviewable game clip data.

Run inside Blender (no external Python dependencies):
  blender --background --python tools/export_mixamo_animation.py -- \
    --input /tmp/qc-mixamo-assets/attack.fbx --name lyra_mx_attack \
    --output /tmp/qc-mixamo-assets/attack-candidate.json \
    --source-title 'Exact Mixamo title' --source-character CH43_NONPBR \
    --source-url https://www.mixamo.com/ --limb RightHand

The output is {bones, clips, meta}; it never edits runtime JavaScript. A sibling
.report.json records bind pose, orientation, source hash, sampling and validation.
--strike/--recovery-start are clip-relative seconds after trimming. Omit them until
contact has been reviewed: the converter does not invent a contact timestamp.
The FBX must contain an animated Mixamo armature. Mesh/skin is not required.
"""
import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

BONES = ['Hips', 'Spine', 'Spine1', 'Spine2', 'Neck', 'Head',
         'LeftShoulder', 'LeftArm', 'LeftForeArm', 'LeftHand',
         'RightShoulder', 'RightArm', 'RightForeArm', 'RightHand',
         'LeftUpLeg', 'LeftLeg', 'LeftFoot', 'LeftToeBase',
         'RightUpLeg', 'RightLeg', 'RightFoot', 'RightToeBase']
PARENTS = [-1, 0, 1, 2, 3, 4, 3, 6, 7, 8, 3, 10, 11, 12, 0, 14, 15, 16, 0, 18, 19, 20]


def canonical(name):
    """Accept mixamorig:Hips, mixamorigHips and numbered Mixamo namespaces."""
    name = name.rsplit('|', 1)[-1]
    name = re.sub(r'^mixamorig\d*[:_]*', '', name, flags=re.IGNORECASE)
    return re.sub(r'[^a-z0-9]', '', name.lower())


def bone_map(arm):
    found = {}
    for wanted in BONES:
        matches = [b.name for b in arm.data.bones if canonical(b.name) == wanted.lower()]
        if len(matches) == 1:
            found[wanted] = matches[0]
    return found


def vector(v):
    return [round(float(x), 7) for x in v]


def rotation(m):
    # Matrix.to_quaternion strips uniform FBX unit scale without retaining it in q.
    q = m.to_quaternion()
    q.normalize()
    return q


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--input', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--name', required=True)
    parser.add_argument('--action', help='Exact Blender action name if an FBX contains multiple takes')
    parser.add_argument('--fps', type=int, default=30)
    parser.add_argument('--start', type=float, default=0, help='Trim start, seconds from action start')
    parser.add_argument('--end', type=float, help='Trim end, seconds from action start')
    parser.add_argument('--strike', type=float, help='Reviewed contact time in the trimmed clip')
    parser.add_argument('--recovery-start', type=float, help='Reviewed recovery start in the trimmed clip')
    parser.add_argument('--limb', choices=BONES)
    parser.add_argument('--loop', action='store_true')
    parser.add_argument('--source-title', required=True)
    parser.add_argument('--source-character', required=True)
    parser.add_argument('--source-url', default='https://www.mixamo.com/')
    parser.add_argument('--hip-height', type=float, help='Override source rest hip height in imported Blender world units')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if args.fps < 1 or args.fps > 120:
        parser.error('--fps must be between 1 and 120')
    source = args.input.resolve()
    if source.suffix.lower() != '.fbx' or not source.is_file():
        parser.error('--input must be an existing FBX file')

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(source), use_anim=True, automatic_bone_orientation=False, use_prepost_rot=True)
    scene = bpy.context.scene
    candidates = [(a, bone_map(a)) for a in scene.objects if a.type == 'ARMATURE']
    compatible = [(a, names) for a, names in candidates if len(names) == len(BONES)]
    if len(compatible) != 1:
        detail = {a.name: [n for n in BONES if n not in names] for a, names in candidates}
        raise ValueError(f'Expected one complete 22-bone Mixamo armature; missing bones by armature: {detail}')
    arm, names = compatible[0]
    if arm.animation_data is None:
        arm.animation_data_create()
    action = bpy.data.actions.get(args.action) if args.action else arm.animation_data.action
    if action is None:
        actions = list(bpy.data.actions)
        if len(actions) == 1 and not args.action:
            action = actions[0]
        else:
            raise ValueError('Choose --action from: ' + ', '.join(a.name for a in actions))
    arm.animation_data.action = action
    if hasattr(action, 'slots') and action.slots and not arm.animation_data.action_slot:
        slots = [s for s in action.slots if s.target_id_type == 'OBJECT']
        if len(slots) != 1:
            raise ValueError('Ambiguous action slots; export one animated armature per FBX')
        arm.animation_data.action_slot = slots[0]
    for track in arm.animation_data.nla_tracks:
        track.mute = True
    source_fps = scene.render.fps / scene.render.fps_base
    first, last = map(float, action.frame_range)
    duration = (last - first) / source_fps
    end = duration if args.end is None else args.end
    if not (0 <= args.start < end <= duration + 1e-5):
        raise ValueError(f'Invalid trim [{args.start}, {end}] for action duration {duration:.6f}s')
    clip_duration = end - args.start
    count = max(2, round(clip_duration * args.fps) + 1)
    # Encode uniform samples with their exact rate, including both source endpoints.
    sample_fps = (count - 1) / clip_duration
    for label, value in [('strike', args.strike), ('recoveryStart', args.recovery_start)]:
        if value is not None and not (0 <= value <= clip_duration):
            raise ValueError(f'{label} must lie inside the trimmed clip')
    if args.strike is not None and args.recovery_start is not None and args.recovery_start < args.strike:
        raise ValueError('Recovery cannot start before contact')

    rest_world = {n: arm.matrix_world @ arm.data.bones[names[n]].matrix_local for n in BONES}
    points = {n: m.translation.copy() for n, m in rest_world.items()}
    # Blender's FBX importer already converts file axes into Blender Z-up. Do not
    # use the rest spine's slope as world up: some characters lean in bind pose.
    left, up, forward = Vector((1, 0, 0)), Vector((0, 0, 1)), Vector((0, -1, 0))
    anatomical_left = points['LeftArm'] - points['RightArm']
    anatomical_left.z = 0
    if anatomical_left.length <= 1e-6 or anatomical_left.normalized().dot(left) < .95:
        raise ValueError('Rest armature does not face Blender -Y with left arm +X; orient the source armature before conversion')
    to_game = Matrix((left, up, forward))
    basis_q = to_game.to_quaternion()
    origin = arm.matrix_world.translation.copy()
    hip_height = args.hip_height if args.hip_height is not None else (points['Hips'] - origin).dot(up)
    if hip_height <= 1e-6:
        raise ValueError('Rest hips are not above armature origin. Supply measured --hip-height; do not use animated frame 0 as bind pose.')
    scale = 1.04 / hip_height
    rest_q = {n: rotation(m) for n, m in rest_world.items()}
    q_frames, hips, raw_hips = [], [], []
    previous = [None] * len(BONES)
    norm_error = 0
    maximum_step = 0
    largest_step = None
    for k in range(count):
        seconds = args.start + clip_duration * k / (count - 1)
        frame = first + seconds * source_fps
        scene.frame_set(math.floor(frame), subframe=frame - math.floor(frame))
        bpy.context.view_layer.update()
        evaluated = arm.evaluated_get(bpy.context.evaluated_depsgraph_get())
        current = {n: evaluated.matrix_world @ evaluated.pose.bones[names[n]].matrix for n in BONES}
        row = []
        for i, n in enumerate(BONES):
            q = basis_q @ rotation(current[n]) @ rest_q[n].inverted() @ basis_q.inverted()
            q.normalize()
            if previous[i] is not None:
                dot = q.dot(previous[i])
                if dot < 0:
                    q.negate()
                    dot = -dot
                angle = math.degrees(2 * math.acos(min(1, max(-1, dot))))
                if angle > maximum_step:
                    maximum_step = angle
                    largest_step = {'bone': n, 'frame': k, 'clipTime': clip_duration * k / (count - 1)}
            norm_error = max(norm_error, abs(q.magnitude - 1))
            previous[i] = q.copy()
            row.extend(round(float(x), 6) for x in [q.x, q.y, q.z, q.w])
        displacement = (to_game @ (current['Hips'].translation - points['Hips'])) * scale
        raw_hips.append(vector(displacement))
        # Gameplay owns movement/collision. Keep only authored vertical posture/bob.
        hips.extend([0.0, round(float(displacement.y), 6), 0.0])
        q_frames.append(row)
    flat_q = [v for row in q_frames for v in row]
    if not all(math.isfinite(v) for v in flat_q + hips):
        raise ValueError('Non-finite animation sample')
    norm_error = max(abs(math.sqrt(sum(v * v for v in flat_q[i:i + 4])) - 1) for i in range(0, len(flat_q), 4))
    seam_angle = max(math.degrees(2 * math.acos(min(1, abs(sum(a * b for a, b in zip(q_frames[0][i:i + 4], q_frames[-1][i:i + 4])))))) for i in range(0, len(BONES) * 4, 4))
    seam_hip = abs(hips[1] - hips[-2])
    clip = {'fps': sample_fps, 'n': count, 'q': flat_q, 'h': hips}
    if args.loop:
        clip['loop'] = True
    if args.strike is not None:
        clip['strike'] = args.strike
    if args.recovery_start is not None:
        clip['recoveryStart'] = args.recovery_start
    if args.limb:
        clip['limb'] = args.limb
    meta = {'provider': 'Adobe Mixamo', 'sourceTitle': args.source_title,
            'sourceCharacter': args.source_character, 'sourceURL': args.source_url,
            'file': source.name, 'sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
            'action': action.name, 'trimSeconds': [args.start, end],
            'retarget': 'Bind-rest world-axis quaternion deltas, game Y-up/+Z-forward; planar hip translation removed; reference rest hip height 1.04',
            'contactReviewed': args.strike is not None}
    warnings = []
    if maximum_step > 60:
        warnings.append('Large adjacent-frame rotation: inspect turns, source discontinuities and trim before integration')
    if args.strike is None:
        warnings.append('No reviewed contact timestamp: do not replace a combat clip until strike/recovery are annotated')
    if args.loop and (seam_angle > 15 or seam_hip > .03):
        warnings.append('Loop endpoints differ; review or trim the seam before integration')
    report = {'meta': meta, 'blender': bpy.app.version_string, 'armature': arm.name,
              'boneMap': names, 'parents': PARENTS,
              'restPositionsGame': {n: vector((to_game @ (p - origin)) * scale) for n, p in points.items()},
              'orientation': {'sourceLeft': vector(left), 'sourceUp': vector(up), 'sourceForward': vector(forward), 'toGameRows': [vector(r) for r in to_game]},
              'sourceFrameRange': [first, last], 'sourceFPS': source_fps,
              'sourceHipHeight': hip_height, 'normalizationScale': scale,
              'clip': {'name': args.name, 'duration': clip_duration, 'fps': sample_fps, 'frames': count,
                       'strike': args.strike, 'recoveryStart': args.recovery_start},
              'validation': {'boneCount': len(BONES), 'quaternionValues': len(flat_q), 'hipValues': len(hips),
                             'finite': True, 'maxQuaternionNormError': norm_error,
                             'maxAdjacentRotationDegrees': maximum_step,
                             'largestAdjacentRotation': largest_step,
                             'loopSeamMaxRotationDegrees': seam_angle, 'loopSeamHipDifference': seam_hip,
                             'horizontalHipTrackZero': all(hips[i] == 0 for i in range(len(hips)) if i % 3 != 1)},
              'sourceHipDisplacementBounds': [[min(v[i] for v in raw_hips), max(v[i] for v in raw_hips)] for i in range(3)],
              'warnings': warnings}
    output = args.output.resolve()
    report_path = args.report.resolve() if args.report else output.with_suffix('.report.json')
    if output == source or report_path in [source, output]:
        raise ValueError('Source, output and report paths must differ')
    output.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({'bones': BONES, 'clips': {args.name: clip}, 'meta': meta}, separators=(',', ':')) + '\n')
    report_path.write_text(json.dumps(report, indent=2) + '\n')
    print('MIXAMO_CANDIDATE', json.dumps({'output': str(output), 'report': str(report_path), 'frames': count, 'duration': clip_duration, 'warnings': warnings}), flush=True)


if __name__ == '__main__':
    main()
