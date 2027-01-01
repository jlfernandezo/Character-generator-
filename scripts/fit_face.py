"""Bounded frontal fit using the generator's actual head deformation chain."""
import numpy as np
from scipy.optimize import least_squares

import face
from controls import CONTROLS
from geometry import head_chain
from photo_skin import validate_points

# All lengths in units of the distance between iris centres.
def measurements(cfg, *, allow_blink=False):
    try:
        pts = np.asarray([*cfg['eyes'],cfg['nose'],cfg['mouth']],float)
        pairs = np.asarray([cfg['features'][key] for key in
                            ('eye_left','eye_right','lid_left','lid_right',
                             'nose_wings','lip_corners','lip_gap')],float)
    except (TypeError,ValueError,KeyError) as exc:
        raise ValueError('Se requiere el JSON completo de detect_face.py') from exc
    origin, axis, down, nose, mouth = validate_points(pts, np.inf)
    if pairs.shape != (7,2,2) or not np.isfinite(pairs).all():
        raise ValueError('Pares de puntos faciales inválidos')
    scale = 2*np.linalg.norm(axis)
    widths = np.linalg.norm(pairs[:,0]-pairs[:,1],axis=1)/scale
    nz,mz = (pts[2:]-origin) @ down / (scale**2/2)
    ew, opening = widths[:2].mean(), widths[2:4].mean()
    nw, mw, gap = widths[4:]
    valid_opening = (allow_blink or opening > .025) and opening < .28
    if not (.24 < ew < .65 and valid_opening and .32 < nw < .94
            and .45 < mw < 1.45 and gap < .6 and min(widths[:2]) > .7*max(widths[:2])):
        raise ValueError('Comprueba los puntos y usa una fotografía frontal')
    return np.array([ew,opening,nw,nz,mw,mz]), gap > .055 or mw > 1.04


# Outline of the face in a frontal photo: length from the eye line to the chin, width at the
# eyes and, as fractions of it, at the nose base, the mouth and the jaw. Ratios of widths taken
# on the same silhouette barely change with the distance of a selfie.
LEVELS = ('nose', 'mouth', 'jaw')
# Source heights of human.py (cm): eye centre, nostril base, lip seam, jaw, chin.
EYE_Z, NOSE_Z, MOUTH_Z, CHIN_Z = .06, -4.13, -6.65, -11.55
JAW_Z = (MOUTH_Z+CHIN_Z)/2
CHIN = [0., 7.9, CHIN_Z]
# The generated beard hangs this far below the chin (cm) at beard_volume 0, and this much more at 1.
BEARD_DROP, BEARD_GAIN = .57, 1.15


def _width(points, y):
    """Width of a closed contour (x right, y down) along the horizontal line at y."""
    xs = []
    for a, b in zip(points, np.roll(points, -1, axis=0)):
        if (a[1]-y)*(b[1]-y) <= 0 and a[1] != b[1]:
            xs.append(a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1]))
    if len(xs) < 2:
        raise ValueError('Contorno facial incompleto')
    return max(xs)-min(xs)


def outline(cfg):
    """[length, eye width, nose/eye, mouth/eye, jaw/eye] in iris distances, or None for older files."""
    data = cfg.get('outline') if isinstance(cfg, dict) else None
    if not data or 'contour' not in data:
        return None
    try:
        contour = np.asarray(data['contour'], float)
        chin = np.asarray(data['chin'], float)
        eyes = np.asarray(cfg['eyes'], float)
        nose = np.asarray(cfg['nose'], float)
        mouth = np.asarray(cfg['mouth'], float)
    except (TypeError, ValueError, KeyError) as exc:
        raise ValueError('Contorno facial inválido') from exc
    if contour.ndim != 2 or contour.shape[1] != 2 or len(contour) < 8 or not np.isfinite(contour).all():
        raise ValueError('Contorno facial inválido')
    iod = np.linalg.norm(eyes[1]-eyes[0])
    axis = (eyes[1]-eyes[0])/iod
    frame = np.array([axis, [-axis[1], axis[0]]])
    local = lambda q: (np.asarray(q)-eyes.mean(0))@frame.T/iod
    c = local(contour)
    length = local(chin)[1]
    levels = dict(nose=local(nose)[1], mouth=local(mouth)[1])
    levels['jaw'] = (levels['mouth']+length)/2
    eye = _width(c, 0.)
    shape = np.array([length, eye]+[_width(c, levels[k])/eye for k in LEVELS])
    if not (1.2 < length < 2.8 and 1.6 < eye < 3. and .5 < shape[2:].min() and shape[2:].max() < 1.25):
        raise ValueError('Contorno facial fuera de rango: usa una foto frontal con la cara completa')
    return shape


def predict_outline(recipe):
    heights = [EYE_Z, NOSE_Z, MOUTH_Z, JAW_Z]
    table = np.asarray(face.PROFILE_WCD)
    w = np.interp(heights, face.PROFILE_Z, table[:, 0])
    c = np.interp(heights, face.PROFILE_Z, table[:, 1])
    sides = np.concatenate([np.column_stack((s*w, c, heights)) for s in (1, -1)])
    p = np.vstack((face.on_globe(1, 0., 0.), sides, CHIN))+face.D
    q = head_chain('01 Rostro', p, recipe)
    iod = 2*q[0, 0]
    # Face Mesh follows the jaw and the chin under a beard (checked against a frontal render
    # aligned by the eyes): compare it with the skin, not with the beard.
    widths = q[1:5, 0]-q[5:9, 0]
    chin = q[9, 2]
    return np.r_[q[0, 2]-chin, widths[0], widths[1:]/widths[0]]/np.r_[iod, iod, 1, 1, 1]


def probes():
    # Correspondences in the local frame of human.py, before any shape changes.
    x,z = face.eye(1,np.arange(4)*np.pi/2)
    lids = np.stack((x,face.gY(1,x,z),z),axis=1)
    return np.vstack((face.on_globe(1,0.,0.),lids,
                      [1.82,9.5,-3.92],[0.,10.,-4.52],
                      [2.57,8.,face.seam(1.)],[0.,9.,face.seam(0.)]))


def predict(recipe):
    p = probes()
    d = face.field('eyeBlinkLeft',p[[2,4]],'Piel',recipe['lid_crease'])
    points = np.vstack((p,p[[2,4]]+d))+face.D
    if recipe.get('makehuman'):
        import mh_mouth
        from mh_finish import sculpt
        # Fit the same closed mouth as the export, including any smile.
        points[6:9] = face.D + np.array([
            [0.,9.,mh_mouth.NOSE_BASE],
            [mh_mouth.HALF_WIDTH,8.,mh_mouth.seam(1.)],
            [0.,9.,mh_mouth.seam(0.)]])
        import npc_eyes
        x,z = npc_eyes.opening(1,recipe)
        for i, row, col in ((1,2,-1),(2,-1,9),(3,2,0),(4,0,9)):
            points[i] = face.D + [x[row,col],face.eY(1,x[row,col],z[row,col]),z[row,col]]
        points=sculpt(points,recipe.get('smile',0.))
    q = head_chain('01 Rostro',points,recipe)
    if not recipe.get('makehuman'):
        q[[2,4]] += .97*recipe['lid_rest']*(q[-2:]-q[[2,4]])
    # Orthographic projection, averaged across symmetric features.
    return np.array([q[1,0]-q[3,0],q[2,2]-q[4,2],2*q[5,0],
                     q[0,2]-q[6,2],2*q[7,0],q[0,2]-q[8,2]])/(2*q[0,0])


def fit(recipe, cfg, locked=(), *, guard_blink=False):
    if recipe['finish'] != 'natural':
        raise ValueError('--fit-face requiere --finish natural')
    if recipe['face_rig'] != 'basic':
        # The controls it moves shape the head with or without the face rig. Measure with
        # the rig's lid model and keep the recipe's own rig (NPC and --rig sms2 need none).
        updated, report = fit(dict(recipe, face_rig='basic'), cfg, locked, guard_blink=guard_blink)
        return dict(updated, face_rig=recipe['face_rig']), dict(report, lid_model='makehuman' if recipe.get('makehuman') else 'basic')
    target, expressive = measurements(cfg, allow_blink=guard_blink)
    shape = outline(cfg)
    glasses = bool(recipe.get('glasses'))
    recipe = dict(recipe)
    shape_report = {}
    if shape is not None:
        recipe, shape_report = fit_outline(recipe, shape, locked, expressive)
    keys = ['eye_size','nose_width','nose_height']
    if not expressive:
        keys.extend(['lid_rest','mouth','mouth_height','midface_length'])
    active = [0,2,3] if expressive else list(range(6))
    blink = guard_blink and target[1] < .08
    if blink:
        keys = [k for k in keys if k != 'lid_rest']
        active = [i for i in active if i != 1]
    if glasses:
        # Corrective lenses magnify or shrink the eyes in the photo: leave eye size and lids alone.
        keys = [k for k in keys if k not in ('eye_size','lid_rest')]
        active = [i for i in active if i > 1]
    keys = [k for k in keys if k not in locked]
    tolerance = np.array([.015,.012,.02,.02,.025,.025])
    def error(c):
        delta=predict(c)-target
        residual=(delta/tolerance)[active]
        if c.get('makehuman') and not expressive:
            # Match the nose-to-mouth interval as well as both absolute levels.
            residual=np.r_[residual,(delta[5]-delta[3])/.016]
        return residual
    updated = recipe.copy()
    if keys:
        x0 = np.array([recipe[k] for k in keys])
        step = np.array([.10 if k=='lid_rest' else .055 for k in keys])
        low = np.maximum([CONTROLS[k].low for k in keys],x0-step)
        high = np.minimum([CONTROLS[k].high for k in keys],x0+step)
        def objective(x):
            c = dict(recipe, **dict(zip(keys,x)))
            return np.r_[error(c), .85*(x-x0)/step]
        result = least_squares(objective,x0,bounds=(low,high),max_nfev=20)
        if result.success:
            updated.update({k:round(float(x),5) for k,x in zip(keys,result.x)})
    if np.linalg.norm(error(updated)) > np.linalg.norm(error(recipe)):
        updated = recipe.copy()
    changed = shape_report.pop('changed',[])+[k for k in keys if recipe[k]!=updated[k]]
    reach = (cfg.get('outline') or {}).get('beard_below') if isinstance(cfg, dict) else None
    if reach is not None and updated.get('beard') and 'beard_volume' not in locked:
        # Hair below the chin in the photo, in cm of this head, against the generated beard.
        q = head_chain('01 Rostro', np.array([face.on_globe(1,0.,0.), face.on_globe(-1,0.,0.)])+face.D, updated)
        iod = q[0,0]-q[1,0]
        volume = round(float(np.clip((float(reach)*iod-BEARD_DROP)/BEARD_GAIN, 0, 1)), 3)
        if volume != updated.get('beard_volume', 0.):
            updated['beard_volume'] = volume
            changed.append('beard_volume')
    if guard_blink:
        shape_report['blink_guard'] = bool(blink)
    return updated, dict(expression_guard=bool(expressive), glasses_guard=glasses, changed=changed, **shape_report)


def fit_outline(recipe, shape, locked=(), expressive=False):
    """Face shape, height and the volume of cheeks and jaw from the outline, before the features.

    The length and the width ratios lead. The eye width counts little: in a selfie the sides
    of the face are some 8 cm farther from the lens than the eyes, and 'face' scales the eyes
    with the sides. A beard hides the jaw: below the nose the outline counts for less. Each
    run moves every control by at most 0.1."""
    from faces import PROFILES
    beard = bool(recipe.get('beard'))
    tolerance = np.array([.07 if beard else .04, .12, .025, .045 if beard else .03, .06 if beard else .04])
    if expressive:
        # A smile or an open mouth moves the cheeks and the jaw line: keep the length and the nose level.
        tolerance[3:] = np.inf
    keys = [k for k in ('face', 'face_height', 'lower_cheek', 'cheeks', 'jaw') if k not in locked]

    def error(r):
        return (predict_outline(r)-shape)/tolerance

    def solve(r):
        if not keys:
            return r
        x0 = np.array([r[k] for k in keys])
        low = np.maximum([CONTROLS[k].low for k in keys], x0-.1)
        high = np.minimum([CONTROLS[k].high for k in keys], x0+.1)
        step = np.array([CONTROLS[k].high-CONTROLS[k].low for k in keys])/2
        def objective(x):
            return np.r_[error(dict(r, **dict(zip(keys, x)))), .35*(x-x0)/step]
        result = least_squares(objective, x0, bounds=(low, high), max_nfev=40)
        return dict(r, **{k: round(float(x), 5) for k, x in zip(keys, result.x)}) if result.success else r
    original = recipe
    shapes = PROFILES if 'face_shape' not in locked else [recipe['face_shape']]
    candidates = [solve(dict(recipe, face_shape=name)) for name in shapes]
    recipe = min(candidates, key=lambda r: np.linalg.norm(error(r)))
    if np.linalg.norm(error(recipe)) > np.linalg.norm(error(original)):
        recipe = original
    changed = [k for k in ('face_shape', *keys) if recipe[k] != original[k]]
    labels = ('largo', 'ancho_ojos', 'nariz', 'boca', 'mandibula')
    return recipe, dict(changed=changed, outline=dict(
        photo=dict(zip(labels, [round(float(v), 3) for v in shape])),
        model=dict(zip(labels, [round(float(v), 3) for v in predict_outline(recipe)]))))
