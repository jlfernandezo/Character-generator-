"""blender -b --python-exit-code 1 -P tests/check_sms2_contact.py -- npc.glb recipe.json"""

import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hand_surface import HandSurface, atlas, transitions
from asset_fit import coords
from grip import device_frame
from phone_contact import planes

args = sys.argv[sys.argv.index('--') + 1 :]
path, source = map(Path, args[:2])
recipe = json.loads(source.read_text()) if source.is_file() else {}
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(path.resolve()))
scene = bpy.context.scene
arm = next(o for o in scene.objects if o.type == 'ARMATURE')
skin = bpy.data.objects['piel']
side = recipe.get('phone_hand', 'left')[0]
bone = arm.pose.bones['hand_' + side]
assert len(arm.pose.bones) == 53


def members(obj, name):
    index = obj.vertex_groups[name].index
    return np.array([any(g.group == index and g.weight > 0.5 for g in v.groups) for v in obj.data.vertices])


if recipe.get('smartphone'):
    basis = np.diag([-1.0, 1.0, 1.0]) @ device_frame(recipe)[1]
    props = bpy.data.objects['accesorios']
    box = coords(props.data)[members(props, bone.name)]
    local = box @ basis
    origin = basis @ ((local.max(0) + local.min(0)) * 0.5)
    half = np.ptp(box @ basis, axis=0) * 500
    assert len(np.unique(np.sign((box - origin) @ basis), axis=0)) == 8 and 3 < half[1] < 8
else:
    if source.name == 'original':
        k = np.array(arm.data.bones['middle_01_l'].head_local)
        w = np.array(bone.bone.matrix_local)
        k = w[:3, :3].T @ (k - w[:3, 3])
        offset = [-(0.36 * k[1] + 0.002), 0.22 * k[1] + 0.0614, k[2] + 0.8632 * k[1] - 0.0821]
        axes = [[0, -0.5736, -0.8192], [0, 0.8192, -0.5736], [1, 0, 0]]
    else:
        offset, axes = recipe['origin'], recipe['axes']
    w = np.array(bone.bone.matrix_local)
    basis = w[:3, :3] @ np.array(axes)[[0, 2, 1]].T * [1, 1, -1]
    origin = w[:3, :3] @ offset + w[:3, 3]
    half = np.array([36.0, 4.8, 75.0])
    recipe['phone_action'] = 'browse'
pad = members(skin, 'thumb_03_' + side)
skin.data.calc_loop_triangles()
faces = np.array([t.vertices[:] for t in skin.data.loop_triangles])
support = np.zeros(len(skin.data.vertices), bool)
for d in ('index', 'middle', 'ring', 'pinky'):
    for i in range(1, 4):
        mask = members(skin, f'{d}_0{i}_{side}')
        assert mask.any(), (d, i)
        support |= mask
grip = support[faces].any(axis=1)
active = {
    g.index
    for g in skin.vertex_groups
    if g.name.endswith('_' + side)
    and g.name.split('_')[0] in ('hand', 'thumb', 'index', 'middle', 'ring', 'pinky')
}
mask = np.array([any(g.group in active and g.weight > 0 for g in v.groups) for v in skin.data.vertices])
selected = mask[faces].any(1)
surface = HandSurface(coords(skin.data), faces, selected)
uv = atlas(skin, selected)
if '--report' not in args:
    assert len(uv) == 4 and not any(uv.values()), uv
if '--blends' in args:
    transitions(path.with_suffix('.hands'))
ad = arm.animation_data
clips = {t.name: t.strips[0].action for t in ad.nla_tracks if 'celular' in t.name or 'telefono' in t.name}
for t in list(ad.nla_tracks):
    ad.nla_tracks.remove(t)
assert len(clips) >= 3, clips
for name, action in clips.items():
    ad.action = action
    rows = []
    for f in range(round(2 * action.frame_range[0]), round(2 * action.frame_range[1]) + 1):
        scene.frame_set(f // 2, subframe=(f % 2) * 0.5)
        graph = bpy.context.evaluated_depsgraph_get()
        transform = np.array(bone.matrix @ bone.bone.matrix_local.inverted())
        vertices = coords(skin.evaluated_get(graph).data)
        v = (((vertices - transform[:3, 3]) @ transform[:3, :3]) - origin) @ basis * 1000
        triangles = v[faces]
        # Reject only triangles proven separated by a box face.
        nearby = ((triangles.min(axis=1) < half + 4) & (triangles.max(axis=1) > -half - 4)).all(axis=1)
        gap = planes(triangles[nearby], half)[1].max(axis=1)
        contact = gap[grip[nearby]].min(initial=4.0)
        tip = v[pad & (abs(v[:, 0]) < half[0] - 2) & (abs(v[:, 2]) < half[2] - 2)]
        y, z = tip[tip[:, 1].argmax(), 1:] if len(tip) else (-100.0, 0.0)
        rows.append([gap.min(initial=4.0), contact, -half[1] - y, z, surface.collisions(vertices)])
    a = np.array(rows)
    touch = a[:, 2] < 1.5
    sweep = np.ptp(a[touch, 3]) if touch.any() else 0.0
    print(
        'CONTACT',
        path.name,
        name,
        len(a),
        'hits',
        sum(a[:, 0] < 0),
        'self-hit samples',
        sum(a[:, 4] > 0),
        'min/max grip, pad, z mm, pairs',
        a.min(0).round(3),
        a.max(0).round(3),
        'sweep',
        round(sweep, 2),
        flush=True,
    )
    if '--report' not in args:
        assert a[:, 4].max() == 0, name
        assert a[:, 0].min() > 0 and a[:, 1].max() < 1.5, name
        if 'celular' in name and recipe.get('phone_action') == 'browse':
            assert sweep > 15 and a[:, 2].max() > 2, name
