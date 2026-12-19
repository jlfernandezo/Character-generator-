"""Gesto de tomar una foto con la cámara réflex colgada (wardrobe.camera): clip Tomar_foto.

Como lo hace una persona: toma la cámara en el pecho con las dos manos (cuadros 4-17), la sube al ojo (17-38),
encuadra, dispara dos veces, la baja (86-108) y recién entonces la suelta (108-124). Mientras la sostiene, las manos
siguen a la cámara cuadro a cuadro.

En el marco del generador (cm, izquierda +X, adelante +Y, arriba +Z), como mobile_motion. El hueso Camera lleva la
cámara del pecho al ojo derecho, nivelada, con el visor a 2 cm del ojo y la pantalla junto a la nariz. La mano derecha
toma la empuñadura (palma contra su lado, índice sobre el disparador, pulgar atrás); la izquierda sostiene el objetivo
desde abajo, palma arriba, con los dedos rodeando el anillo de zoom (nada delante del objetivo). Dos disparos y vuelta al pecho. Si el personaje lleva teléfono en la izquierda, dispara con
una mano y la izquierda queda en reposo. 145 cuadros a 24 fps; el último igual al primero.
"""
import math
import numpy as np
from mobile_motion import arm_pose, smooth, turn, frame_of, MIRROR, X, Y, Z
from grip import unit

A = np.array
I = np.eye(3)
END = 145
SHOTS = ((52, 56), (68, 72))                  # cuadros en que el índice baja y vuelve
# En ejes de la cámara (X ancho, Y hacia el objetivo, Z arriba; origen en el centro del cuerpo)
EYEPIECE = A([.3, -3.3, 4.05])
RIGHT_PALM = A([-7.35, 1.1, -.7])               # contra el lado de la empuñadura
# Mano izquierda: palma bajo el costado izquierdo del objetivo (40 grados desde abajo), mirando a su eje, a la altura
# del anillo de zoom; los dedos lo rodean por debajo hacia la derecha y el pulgar va por su costado izquierdo, fuera
# del cono del cristal
LEFT_PALM = A([.6+5.2*math.sin(math.radians(40)), 3.2, -.2-5.2*math.cos(math.radians(40))])   # punto de la palma dentro de la mano: ~1,8 cm bajo la piel
LEFT_NORMAL = A([-math.sin(math.radians(40)), 0., math.cos(math.radians(40))])
RELIEF = 2.0                                    # visor a 2 cm del ojo
LEFT_FINGERS = A([-.77, .15, -.64])
LENS_FRONT = 9.62                               # frente del objetivo (cristal) en ejes de la cámara
LENS_AXIS = A([.6, 0., -.2])


def hand_frame(bones, side):
    """Ejes de la mano en reposo: dedos, pulgar, palma (columnas)."""
    wr, palm, _ = bones[side+'Hand']
    d = unit(palm-wr)
    t = bones[side+'ThumbMetacarpal'][1]-wr
    t = unit(t-(t@d)*d)
    n = np.cross(d, t)*(1 if side == 'Right' else -1)
    return np.column_stack((d, t, n))


def target_frame(side, d, n):
    d = unit(d)
    n = unit(n-(n@d)*d)
    t = np.cross(n, d)*(1 if side == 'Right' else -1)
    return np.column_stack((d, t, n))


def camera_at(rest, aim, f):
    """Centro y giro de la cámara en el cuadro f: sube en arco del pecho al ojo y vuelve."""
    up = smooth(f, 17, 38)*(1-smooth(f, 86, 108))      # sube y baja con las dos manos ya en la cámara
    origin, tilt = rest
    centre, level = aim
    sway = math.sin((f-36)*math.pi/40)*smooth(f, 36, 44)*(1-smooth(f, 80, 86))
    p = origin+(centre-origin)*up+A([0, 5.5*math.sin(math.pi*up), 0])
    p = p+A([.25*sway, 0, .15*sway])
    q = slerp(tilt, level, up)
    return p, q, up


def slerp(a, b, t):
    """Giro de a hacia b en la fracción t (sin scipy: corre dentro de Blender)."""
    rel = a.T@b
    ang = math.degrees(math.acos(max(-1., min(1., (np.trace(rel)-1)/2))))
    if ang < 1e-6:
        return a.copy()
    axis = A([rel[2, 1]-rel[1, 2], rel[0, 2]-rel[2, 0], rel[1, 0]-rel[0, 1]])
    return a@turn(axis, ang*t)


def aim(bones, eye):
    """Cámara nivelada, visor frente al ojo derecho."""
    level = I
    return eye+A([0, RELIEF, 0])-level@EYEPIECE, level


def reach(bones, side, wrist, rot, w, pole):
    """Brazo hacia la cámara en la fracción w: la muñeca va del reposo a su lugar por delante del cuerpo (arco de
    hasta 9 cm hacia adelante) y el brazo se resuelve en cada cuadro; nunca cruza el torso."""
    shoulder = bones[side+'UpperArm'][0]
    rest = bones[side+'Hand'][0]
    goal = rest+(wrist-rest)*w+A([0, 9.*math.sin(math.pi*w), 0])
    upper = np.linalg.norm(bones[side+'LowerArm'][0]-shoulder)
    lower = np.linalg.norm(rest-bones[side+'LowerArm'][0])
    v = goal-shoulder
    far = .995*(upper+lower)
    if np.linalg.norm(v) > far:
        goal = shoulder+v*far/np.linalg.norm(v)
    turn_w = slerp(I, rot, w)
    return {k: (v_, 1.) for k, v_ in arm_pose(bones, side, goal, turn_w, pole).items()}


def pose(bones, rest, target, f, one_hand):
    p, q, up = camera_at(rest, target, f)
    hold = smooth(f, 4, 17)*(1-smooth(f, 108, 124))     # primero la toma en el pecho, al final la suelta
    out = {}
    origin, tilt = rest
    out['Camera'] = (q@tilt.T, 1., p-origin)
    # mano derecha en la empuñadura
    d = q@unit(A([0, .3, 1]))
    n = q@X
    F1 = target_frame('Right', d, n)
    F0 = hand_frame(bones, 'Right')
    rot = F1@F0.T
    length = np.linalg.norm(bones['RightHand'][1]-bones['RightHand'][0])
    wrist = p+q@RIGHT_PALM-F1[:, 0]*length
    out.update(reach(bones, 'Right', wrist, rot, hold, A([-.55, -.35, -1.])))
    if not one_hand:
        d = q@unit(LEFT_FINGERS)
        F1 = target_frame('Left', d, q@LEFT_NORMAL)
        F0 = hand_frame(bones, 'Left')
        rot = F1@F0.T
        length = np.linalg.norm(bones['LeftHand'][1]-bones['LeftHand'][0])
        wrist = p+q@LEFT_PALM-F1[:, 0]*length
        out.update(reach(bones, 'Left', wrist, rot, hold, A([.25, -.3, -1.])))
    look = smooth(f, 24, 38)*(1-smooth(f, 86, 104))
    out['Head'] = (turn(X, -4.)@turn(Z, 3.), look)
    return out, hold


def fingers(f, hold, one_hand):
    """Ángulos de las manos (hand.resolve) para el cuadro f, con el índice que dispara."""
    import hand as H
    press = float(sum(smooth(f, a, a+2)-smooth(f, b, b+2) for a, b in SHOTS))
    hold = float(hold)
    right = H.resolve({'grip': .62*hold, 'index': {'curl': .18+.22*press}, 'thumb': {'curl': .25, 'opposition': .15}})['angles']
    left = None if one_hand else H.resolve({'grip': .38*hold, 'thumb': {'curl': .2, 'opposition': .45*hold}})['angles']
    return right, left


def eye_of(parts, scale):
    """Frente de la córnea derecha (la derecha del personaje es -X)."""
    import face as fc
    from asset_fit import coords
    pts = np.concatenate([coords(ob.data)/scale for ob, s, k in parts if s == '01 Rostro' and k in fc.EYEBALL])
    right = pts[pts[:, 0] < 0]
    c = right.mean(0)
    return A([c[0], right[:, 1].max(), c[2]])


def animate(arm, bones, scale, parts, recipe, frames, camera):
    import bpy
    import hand as H
    from mathutils import Matrix, Quaternion, Vector
    scene = bpy.context.scene
    rest = (A(camera['origin'], float), A(camera['tilt'], float))
    target = aim(bones, eye_of(parts, scale))
    one_hand = bool(recipe.get('phone'))
    if arm.animation_data and arm.animation_data.action:
        arm.animation_data.action.use_fake_user = True
        arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    arm.animation_data_create()
    act = bpy.data.actions.new('Tomar_foto')
    arm.animation_data.action = act
    prev = {}
    s = np.asarray(scale, float)

    def key(name, r, w, loc=None):
        pb = arm.pose.bones[name]
        pb.rotation_mode = 'QUATERNION'
        base = pb.bone.matrix_local.to_quaternion()
        q = base.inverted()@Matrix(MIRROR@r@MIRROR).to_quaternion()@base
        q = Quaternion((1, 0, 0, 0)).slerp(q, float(w))
        if name in prev and prev[name].dot(q) < 0:
            q.negate()
        prev[name] = q.copy()
        pb.rotation_quaternion = q
        pb.keyframe_insert(data_path='rotation_quaternion', frame=f, group=name)
        if loc is not None:
            pb.location = pb.bone.matrix_local.to_3x3().inverted()@Vector((A(loc)*s).tolist())
            pb.keyframe_insert(data_path='location', frame=f, group=name)

    hands = [s_+'Hand' for s_ in ('Left', 'Right')]
    digits = [s_+b for s_ in ('Left', 'Right') for d in H.BONES.values() for b in d]
    for f in range(1, END+1):
        g = 1 if f == END else f                     # bucle cerrado
        result, hold = pose(bones, rest, target, g, one_hand)
        for name, value in result.items():
            key(name, value[0], value[1], value[2] if len(value) > 2 else None)
        right, left = fingers(g, hold, one_hand)
        for side, angles in (('Right', right), ('Left', left)):
            if angles is None:
                continue
            for name, steps in H.rotations(angles, side, frames).items():
                if name in hands:
                    continue                          # la muñeca la pone arm_pose
                pb = arm.pose.bones[name]
                pb.rotation_mode = 'QUATERNION'
                qb = pb.bone.matrix_local.to_quaternion()
                r = Quaternion()
                for axis, ang in steps:
                    r = r@Quaternion(Vector(axis), ang)
                q = qb.inverted()@r@qb
                if name in prev and prev[name].dot(q) < 0:
                    q.negate()
                prev[name] = q.copy()
                pb.rotation_quaternion = q
                pb.keyframe_insert(data_path='rotation_quaternion', frame=f, group=name)
    scene.frame_start, scene.frame_end = 1, END
    scene.frame_set(1)
    return dict(clip='Tomar_foto', frames=END, fps=scene.render.fps, shots=[list(x) for x in SHOTS], one_hand=one_hand)


def check_export(path, motion):
    """El clip existe, dura lo pedido y mueve la cámara y los dos brazos (o el derecho)."""
    import json
    import struct
    with path.open('rb') as stream:
        stream.seek(12)
        size, _ = struct.unpack('<II', stream.read(8))
        doc = json.loads(stream.read(size))
    actions = {a['name']: a for a in doc.get('animations', [])}
    if motion['clip'] not in actions:
        raise ValueError('Falta el clip Tomar_foto en el GLB')
    action = actions[motion['clip']]
    need = {'Camera', 'RightUpperArm', 'RightLowerArm', 'RightHand', 'RightIndexProximal', 'Head'}
    if not motion['one_hand']:
        need |= {'LeftUpperArm', 'LeftLowerArm', 'LeftHand'}
    moved = {doc['nodes'][ch['target']['node']]['name'] for ch in action['channels']}
    if not need <= moved:
        raise ValueError('Tomar_foto no mueve: '+', '.join(sorted(need-moved)))
    if not any(ch['target']['path'] == 'translation' and doc['nodes'][ch['target']['node']]['name'] == 'Camera'
               for ch in action['channels']):
        raise ValueError('Tomar_foto no traslada la cámara')
    return sorted(actions)
