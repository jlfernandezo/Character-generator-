"""Offline phone contact for SMS2 GLBs, after capture and joint limits."""

import argparse
import json
from pathlib import Path
import time

import numpy as np
from scipy.spatial.transform import Rotation, Slerp

import joints
from npc import _accessor
from mobile_motion import interaction, turn, Y, Z
from grip import device_frame


def matrix(node):
    m = np.eye(4)
    m[:3, :3] = Rotation.from_quat(node.get('rotation', [0, 0, 0, 1])).as_matrix()
    m[:3, 3] = node.get('translation', [0, 0, 0])
    return m


def sample(times, values, frames):
    if len(times) == 1:
        return np.repeat(Rotation.from_quat(values).as_matrix(), len(frames), axis=0)
    return Slerp(times, Rotation.from_quat(values))(np.clip(frames, times[0], times[-1])).as_matrix()


class Contact:
    def __init__(self, path, recipe=None):
        self.doc, self.chunks = joints.read_glb(path)
        self.data = bytearray(self.chunks[0][1])
        self.nodes = self.doc['nodes']
        self.names = [n['name'] for n in self.nodes]
        self.side = (recipe or {}).get('phone_hand', 'left')[0]
        self.hand = self.names.index('hand_' + self.side)
        self.indices = [
            self.names.index(f'{d}_0{i}_{self.side}')
            for d in ('index', 'middle', 'ring', 'pinky', 'thumb')
            for i in range(1, 4)
        ]
        self.rest = np.stack([matrix(n) for n in self.nodes])
        skin = self.doc['skins'][0]
        ids = skin['joints']
        inv = self.acc(skin['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1)
        self.inverse = np.eye(4)[None].repeat(len(self.nodes), axis=0)
        self.inverse[ids] = inv
        wrist = self.inverse[self.hand]
        mesh = self.doc['meshes'][self.nodes[self.names.index('piel')]['mesh']]
        (p,) = mesh['primitives']
        a = p['attributes']
        xyz = self.acc(a['POSITION'])
        bones = np.array(ids)[self.acc(a['JOINTS_0'])]
        weights = self.acc(a['WEIGHTS_0'])
        self.head = xyz[bones[np.arange(len(xyz)), weights.argmax(1)] == self.names.index('head')]
        faces = self.acc(p['indices']).reshape(-1, 3)
        mask = (np.isin(bones, [self.hand] + self.indices) & (weights > 0)).any(axis=1)
        faces = faces[mask[faces].any(axis=1)]
        used, remap = np.unique(faces, return_inverse=True)
        self.used = used
        self.faces = remap.reshape(-1, 3)
        self.xyz = np.column_stack((xyz[used], np.ones(len(used))))
        self.bones, self.weights = bones[used], weights[used]
        self.owner = self.bones[np.arange(len(used)), self.weights.argmax(1)]
        self.recipe = recipe
        if recipe:
            # Recover the actual box after seating, not its nominal translation.
            _, basis = device_frame(recipe)
            gltf = np.array([[-1, 0, 0], [0, 0, 1], [0, -1, 0]])
            frame = gltf @ basis
            accessory = self.doc['meshes'][self.nodes[self.names.index('accesorios')]['mesh']]
            a = accessory['primitives'][0]['attributes']
            vertices = self.acc(a['POSITION'])[np.array(ids)[self.acc(a['JOINTS_0'])[:, 0]] == self.hand]
            local = vertices @ frame
            # UV/normal seams may duplicate a subset of the eight corners.
            mid = (local.min(0) + local.max(0)) * 0.5
            self.center = wrist[:3, :3] @ frame @ mid + wrist[:3, 3]
            self.frame = wrist[:3, :3] @ frame
            self.half = np.ptp(local, axis=0) / 2
            if (
                not np.allclose(np.abs(local - mid), self.half, atol=1e-5)
                or not 0.003 < self.half[1] < 0.008
            ):
                raise ValueError('Se requiere un teléfono de atlas en la mano elegida')
        else:
            k = self.rest[self.indices[3], :3, 3]
            self.center, self.frame = capture_frame(k)
            self.half = np.array([0.036, 0.0048, 0.075])

    def blend_joints(self, finish):
        """Diffuse sharp weight steps across one ring of the reduced hand."""
        mesh = self.doc['meshes'][self.nodes[self.names.index('piel')]['mesh']]
        a = mesh['primitives'][0]['attributes']
        ids = np.array(self.doc['skins'][0]['joints'])
        # UV and normal splits need exactly the same corrections on each copy.
        _, first, weld = np.unique(self.xyz, axis=0, return_index=True, return_inverse=True)
        weld = weld.ravel()
        src = np.zeros((len(first), len(self.nodes)))
        np.add.at(src, (np.arange(len(first))[:, None], self.bones[first]), self.weights[first])
        f = weld[self.faces]
        u, v = np.unique(np.c_[f.ravel(), np.roll(f, 1, axis=1).ravel()], axis=0).T
        avg = np.zeros_like(src)
        np.add.at(avg, u, src[v])
        avg /= np.maximum(avg.sum(1, keepdims=True), 1.0e-8)
        lower = self.names.index('lowerarm_' + self.side)
        wrist = (src[:, lower] > 0) & (src[:, self.hand] > 0)
        if finish:
            # Thin decimation slivers fold inside the compressed side of
            # the wrist during calls. Regularise the bind ring once before
            # playback, without changing the palm or fingertip positions.
            xyz = self.xyz[first, :3]
            center = np.zeros_like(xyz)
            np.add.at(center, u, xyz[v])
            center /= np.maximum(np.bincount(u, minlength=len(first))[:, None], 1)
            web = (src[:, self.indices[:12:3]] > 0.15).sum(axis=1) > 1
            use = np.where((wrist | (web & (not self.recipe)))[weld])[0]
            # Use a larger fraction of the local edge length on small hands.
            palm = np.linalg.norm(self.rest[self.indices[3], :3, 3])
            amount = np.clip(0.026 / palm, 0.27, 0.38)
            shift = (np.where(wrist, amount, 0.38)[:, None] * (center - xyz))[weld[use]]
            shift /= np.maximum(1, np.linalg.norm(shift, axis=1, keepdims=True) / 0.002)
            self.xyz[use, :3] += shift
            self.acc(a['POSITION'])[self.used[use]] = self.xyz[use, :3]
        if self.recipe:
            return
        # Soften wrist compression during calls. Preserve a stronger
        # local influence at the fingertips through interrupted blends.
        if finish:
            src[wrist] += 0.35 * (avg[wrist] - src[wrist])
        take = np.isin(self.owner[first], self.indices) | wrist
        result = 0.2 * src + 0.8 * avg
        result[wrist] = src[wrist]
        distal = np.isin(self.owner[first], self.indices[2:12:3])
        result[distal] = 0.5 * src[distal] + 0.5 * avg[distal]
        result = result[weld]
        use = np.where(take[weld])[0]
        jj = np.argsort(-result[use][:, ids], axis=1)[:, :4]
        ww = np.take_along_axis(result[use][:, ids], jj, axis=1)
        ww /= ww.sum(axis=1, keepdims=True)
        # Do not diffuse away the last majority-weight patch on a
        # sparsely sampled phalanx. Keep all seam copies identical.
        for bone in self.indices:
            owned = ids[jj[:, 0]] == bone
            if owned.any() and ww[owned, 0].max() <= 0.5:
                patch = owned & (ww[:, 0] == ww[owned, 0].max())
                ww[patch, 1:] *= 0.49 / (1.0 - ww[patch, :1])
                ww[patch, 0] = 0.51
        self.acc(a['JOINTS_0'])[self.used[use]] = jj
        self.acc(a['WEIGHTS_0'])[self.used[use]] = ww
        self.bones[use], self.weights[use] = ids[jj], ww
        self.owner[use] = ids[jj[:, 0]]

    def acc(self, i):
        return _accessor(self.doc, self.data, 0, i)

    def skin(self, rotations):
        # Local FK, then exact linear blend skinning in wrist space.
        world = self.inverse[self.hand] @ np.linalg.inv(self.inverse)
        for j, i in enumerate(self.indices):
            parent = self.hand if j % 3 == 0 else self.indices[j - 1]
            m = self.rest[i].copy()
            m[:3, :3] = rotations[j]
            world[i] = world[parent] @ m
        transforms = (world @ self.inverse)[self.bones, :, :]
        skin = np.einsum('ij,ijkl,il->ik', self.weights, transforms, self.xyz)
        return (skin[:, :3] - self.center) @ self.frame

    def tracks(self, clip, ids=None):
        if ids is None:
            ids = self.indices
        channels = {
            ch['target']['node']: clip['samplers'][ch['sampler']]
            for ch in clip['channels']
            if ch['target']['path'] == 'rotation'
        }
        length = max(self.acc(s['input'])[-1, 0] for s in channels.values())
        times = np.linspace(0, length, round(length * 24) + 1)
        rotations = np.repeat(self.rest[ids, :3, :3][None], len(times), axis=0)
        for j, i in enumerate(ids):
            if i in channels:
                s = channels[i]
                rotations[:, j] = sample(self.acc(s['input'])[:, 0], self.acc(s['output']), times)
        return times, rotations

    def add(self, values, kind):
        data = np.asarray(values, dtype='<f4').tobytes()
        views = self.doc['bufferViews']
        views.append(dict(buffer=0, byteOffset=len(self.data), byteLength=len(data)))
        self.data.extend(data)
        acc = dict(bufferView=len(views) - 1, componentType=5126, count=len(values), type=kind)
        if kind == 'SCALAR':
            acc.update(min=[0.0], max=[float(values[-1])])
        self.doc['accessors'].append(acc)
        return len(self.doc['accessors']) - 1

    def replace(self, clip, times, rotations, ids=None):
        if ids is None:
            ids = self.indices
        clip['channels'] = [
            ch
            for ch in clip['channels']
            if ch['target']['node'] not in ids or ch['target']['path'] != 'rotation'
        ]
        t = self.add(times, 'SCALAR')
        for j, i in enumerate(ids):
            q = Rotation.from_matrix(rotations[:, j]).as_quat()
            q[np.einsum('ij,j->i', q, q[0]) < 0] *= -1
            s = len(clip['samplers'])
            clip['samplers'].append(dict(input=t, output=self.add(q, 'VEC4'), interpolation='LINEAR'))
            clip['channels'].append(dict(sampler=s, target=dict(node=i, path='rotation')))

    def save(self, path):
        self.doc['buffers'][0]['byteLength'] = len(self.data)
        joints.write_glb(path, self.doc, [(self.chunks[0][0], bytes(self.data))] + self.chunks[1:])


def fitted(contact, mode):
    """Solve pressure in the actual reduced, skinned thumb. Sweep parallel to glass."""
    rest = contact.rest[contact.indices, :3, :3]
    if mode != 'browse':
        return lambda phase: rest
    i = contact.indices[13]
    joint = contact.inverse[contact.hand] @ np.linalg.inv(contact.inverse[i])
    basis = joint[:3, :3].T @ contact.frame
    pad = (contact.owner == contact.indices[-1]) & (contact.skin(rest)[:, 1] < 0)

    def pose(sweep, press):
        result = rest.copy()
        result[13] = rest[13] @ basis @ turn(Y, sweep) @ turn(Z, press) @ basis.T
        return result

    lo, hi = 0.0, 25.0
    for _ in range(15):
        mid = (lo + hi) * 0.5
        p = contact.skin(pose(0, mid))[pad]
        if p[:, 1].max() < -contact.half[1] - 0.00055:
            lo = mid
        else:
            hi = mid

    def sample_pose(phase):
        swipe, pressure = interaction(1 + 144 * phase)
        span = np.clip(0.036 / contact.half[0], 1.0, 1.17)
        return pose(swipe * span, pressure * lo)

    return sample_pose


def swivel(source, target):
    u = source / np.linalg.norm(source)
    v = target / np.linalg.norm(target)
    axis = np.cross(u, v)
    x, y, z = axis
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + k + k @ k / (1 + u @ v)


def mirror_capture(contact, clip):
    """SMS2 authors the phone on the left. Swap the two arms at the chest.

    Rest-space reflections include each joint's roll. World directions are
    mirrored, while the per-bone rotations stay proper rotations.
    """
    arms = [
        [contact.names.index(n + '_' + s) for n in ('clavicle', 'upperarm', 'lowerarm', 'hand')]
        for s in 'lr'
    ]
    chest = contact.names.index('spine_03')
    reflect = np.diag([-1.0, 1.0, 1.0])

    def mapping(src, dst):
        return contact.inverse[dst, :3, :3] @ reflect @ contact.inverse[src, :3, :3].T

    times, tracks = contact.tracks(clip, arms[0] + arms[1])
    mapped = np.empty_like(tracks)
    for j in (0, 1):
        parent = mapping(chest, chest)
        for k, (src, dst) in enumerate(zip(arms[j], arms[1 - j])):
            child = mapping(src, dst)
            mapped[:, 4 * (1 - j) + k] = parent @ tracks[:, 4 * j + k] @ child.T
            parent = child
    contact.replace(clip, times, mapped, arms[0] + arms[1])
    # The old left grip belongs to the phone. Restore the relaxed hand.
    left = [contact.names.index(contact.names[i][:-1] + 'l') for i in contact.indices]
    contact.replace(clip, times[[0, -1]], np.repeat(contact.rest[left, :3, :3][None], 2, axis=0), left)
    return mapping(arms[0][-1], arms[1][-1])


def align_arm(contact, clip, times):
    """Keep capture's device target and elbow pole, correcting the wrist frame."""
    reflection = mirror_capture(contact, clip) if contact.side == 'r' else np.eye(3)
    ids = [contact.names.index(name + '_' + contact.side) for name in ('upperarm', 'lowerarm', 'hand')]
    _, tracks = contact.tracks(clip, ids)
    # The atlas uses +Z down the glass, +Y into the back; SMS2 uses
    # +Y towards the earpiece, +Z into the back.
    nominal = capture_frame(contact.rest[contact.names.index('middle_01_l'), :3, 3])
    nominal = (
        reflection @ nominal[0],
        reflection @ nominal[1] @ np.diag([np.sign(np.linalg.det(reflection)), 1, 1]),
    )
    correction = Rotation.from_matrix(
        nominal[1] @ np.diag([np.sign(np.linalg.det(contact.frame)), 1, 1]) @ contact.frame.T
    ).as_matrix()
    a, b = contact.rest[ids[1:], :3, 3]
    if 'telefono' in clip['name']:
        head, neck, clav = [contact.names.index(n) for n in ('head', 'neck_01', 'clavicle_' + contact.side)]
        _, torso = contact.tracks(clip, [neck, head, clav])
        skull = contact.head @ contact.inverse[head, :3, :3].T + contact.inverse[head, :3, 3]
    for index, rotations in enumerate(tracks):
        upper, lower, hand = rotations
        fore = upper @ lower
        wrist = fore @ hand
        elbow = upper @ a
        end = elbow + fore @ b
        target = wrist @ correction
        calling = 'telefono' in clip['name']
        if calling:
            rn, rh, rc = torso[index]
            offset = contact.rest[neck, :3, 3] + rn @ contact.rest[head, :3, 3] - contact.rest[clav, :3, 3]
            face = (skull @ (rn @ rh).T + offset) @ rc - contact.rest[ids[0], :3, 3]
        # A small hand can require a wrist fold to reach the ear at the
        # captured angle. Tilt the detachable case towards the forearm,
        # solving both cheek clearance and the elbow again at each step.
        attempts = 6 if calling and not contact.recipe else 1
        for step in range(attempts):
            goal = end + wrist @ nominal[0] - target @ contact.center
            if calling:
                normal = target @ contact.frame[:, 1]
                back = (goal + target @ contact.center) @ normal
                required = (face @ normal).max() + contact.half[1] + 0.012
                goal += normal * (required - back)
            length = np.linalg.norm(goal)
            direction = goal / length
            along = (length**2 + a @ a - b @ b) / (2 * length)
            pole = elbow - direction * (direction @ elbow)
            hinge = along * direction + np.sqrt(max(0, a @ a - along**2)) * pole / np.linalg.norm(pole)
            if step == attempts - 1:
                break
            axis = target @ contact.rest[ids[2], :3, :3].T @ b
            turn_to_arm = Rotation.from_matrix(swivel(axis, goal - hinge)).as_rotvec()
            angle = np.linalg.norm(turn_to_arm)
            if angle <= np.radians(58):
                break
            target = Rotation.from_rotvec(turn_to_arm * (1 - np.radians(58) / angle)).as_matrix() @ target
        up = swivel(elbow, hinge) @ upper
        low = swivel(end - elbow, goal - hinge) @ fore
        # Share twist with the forearm, keeping the solved wrist position.
        rel = low.T @ target @ contact.rest[ids[2], :3, :3].T
        twist = np.arctan2(rel[0, 2] - rel[2, 0], rel[0, 0] + rel[2, 2])
        low = low @ Rotation.from_rotvec([0, twist, 0]).as_matrix()
        rotations[:] = up, up.T @ low, low.T @ target
    contact.replace(clip, times, tracks, ids)


def capture_frame(k):
    center = np.array([-(0.36 * k[1] + 0.002), 0.22 * k[1] + 0.0614, k[2] + 0.8632 * k[1] - 0.0821])
    basis = np.array([[0, 1, 0], [-0.5736, 0, -0.8192], [-0.8192, 0, 0.5736]])
    return center, basis


def share_capture(contact, reference):
    """Use one pre-fit capture for both LODs of the same passenger.

    Independent retargets can put the device at different world positions.
    Only share the browsing arm, leaving fingers to the per-mesh solver.
    """
    names = [bone + '_l' for bone in ('upperarm', 'lowerarm', 'hand')]
    ids = [contact.names.index(n) for n in names]
    other = [reference.names.index(n) for n in names]
    if not np.allclose(contact.inverse[ids], reference.inverse[other], atol=1e-6):
        raise ValueError('El brazo de referencia no corresponde al mismo esqueleto')
    clips = {clip['name']: clip for clip in reference.doc.get('animations', [])}
    for clip in contact.doc.get('animations', []):
        name = clip['name']
        if 'celular' not in name:
            continue
        if name not in clips:
            raise ValueError('Falta la captura de referencia para ' + name)
        times, rotations = reference.tracks(clips[name], other)
        if not np.array_equal(times, contact.tracks(clip, ids)[0]):
            raise ValueError('Duración de referencia distinta para ' + name)
        contact.replace(clip, times, rotations, ids)


def solve(contact):
    clips = contact.doc.get('animations', [])
    if not any('celular' in c['name'] for c in clips):
        raise ValueError('Aplicar después del retarget de SMS2')
    if not contact.recipe:
        contact.blend_joints(finish=False)
    contact.blend_joints(finish=True)
    if contact.recipe:
        mode = contact.recipe.get('phone_action', 'hold')
        hold = fitted(contact, 'hold')
        gesture = fitted(contact, mode)
    else:
        from phone_fit import fit_dynamic

        mode = 'browse'
        gesture = fit_dynamic(contact)

        def hold(phase):
            return gesture(0.0)

    for clip in clips:
        if not contact.recipe and clip['name'] == 'reposo-loop':
            # SMS2 squeezes the open digits together in idle. Retain the
            # capture's relaxation rhythm but limit lateral convergence
            # during the approach to, and release of, the detachable prop.
            times, r = contact.tracks(clip)
            bind = contact.rest[contact.indices, :3, :3]
            delta = Rotation.from_matrix((bind.transpose(0, 2, 1) @ r).reshape(-1, 3, 3))
            reduced = Rotation.from_rotvec(delta.as_rotvec() * [0.7, 0.25, 0.15])
            contact.replace(clip, times, bind @ reduced.as_matrix().reshape(r.shape))
            continue
        if not contact.recipe and not any(s in clip['name'] for s in ('celular', 'telefono')):
            continue
        times, _ = contact.tracks(clip)
        if 'celular' in clip['name'] or 'telefono' in clip['name']:
            align_arm(contact, clip, times)
        pose = gesture if 'celular' in clip['name'] else hold
        # The integrated prop follows the wrist even in non-phone clips.
        # Identical grip at both ends prevents a second curl on crossfade.
        if pose is hold or mode != 'browse':
            times = times[[0, -1]]
        rotations = np.stack([pose(t / times[-1]) for t in times])
        contact.replace(clip, times, rotations)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument(
        '--recipe', type=Path, help='Receta con teléfono integrado. Sin receta ajusta la caja de SMS2.'
    )
    parser.add_argument('--motion-reference', type=Path, help='Otro LOD animado de la misma persona, antes del ajuste')
    args = parser.parse_args()
    if args.motion_reference and (args.recipe or args.motion_reference.resolve() == args.output.resolve()):
        parser.error('Usa una referencia independiente con el teléfono desmontable')
    if args.output.suffix.lower() != '.glb':
        parser.error('Usa una ruta de salida .glb')
    if args.source.resolve() == args.output.resolve():
        parser.error('Usa otra ruta para la copia corregida')
    start = time.process_time()
    contact = Contact(args.source, json.loads(args.recipe.read_text()) if args.recipe else None)
    if args.motion_reference:
        share_capture(contact, Contact(args.motion_reference))
    solve(contact)
    import hand_atlas

    hand_atlas.finish(contact)
    basis = contact.frame[:, [0, 2, 1]] * [np.sign(np.linalg.det(contact.frame)), -1, 1]
    contract = dict(
        bone=contact.names[contact.hand],
        origin=contact.center.tolist(),
        axes=basis.T.tolist(),
        half=contact.half[[0, 2, 1]].tolist(),
        embedded=bool(args.recipe),
        action=contact.recipe.get('phone_action', 'hold') if contact.recipe else 'browse',
    )
    args.output.with_suffix('.phone.json').write_text(json.dumps(contract, indent=2))
    contact.save(args.output)
    print('CPU %.3f s' % (time.process_time() - start))


if __name__ == '__main__':
    main()
