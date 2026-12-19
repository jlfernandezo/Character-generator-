"""Bounded frontal fit using the generator's actual head deformation chain."""
import numpy as np
from scipy.optimize import least_squares

import face
from controls import CONTROLS
from geometry import head_chain
from photo_skin import validate_points

# All lengths in units of the distance between iris centres.
def measurements(cfg):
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
    if not (.24 < ew < .65 and .025 < opening < .28 and .32 < nw < .94
            and .45 < mw < 1.45 and gap < .6 and min(widths[:2]) > .7*max(widths[:2])):
        raise ValueError('Comprueba los puntos y usa una fotografía frontal')
    return np.array([ew,opening,nw,nz,mw,mz]), gap > .055 or mw > 1.04


# Outline probes in the source frame of human.py: skull sides at eye level, chin at the midline.
SIDES = [[7.27,-.85,-.5],[-7.27,-.85,-.5]]
CHIN = [0.,7.9,-11.55]
# The generated beard lowers the chin outline by about this much (cm, measured at 30k).
BEARD_DROP = .57


def outline(cfg):
    """Face width and eye-to-chin length in iris distances, or None for older JSON files."""
    data = cfg.get('outline') if isinstance(cfg, dict) else None
    if not data:
        return None
    try:
        sides = np.asarray(data['sides'],float)
        chin = np.asarray(data['chin'],float)
        eyes = np.asarray(cfg['eyes'],float)
    except (TypeError,ValueError,KeyError) as exc:
        raise ValueError('Contorno facial inválido') from exc
    iod = np.linalg.norm(eyes[1]-eyes[0])
    axis = (eyes[1]-eyes[0])/iod
    down = np.array([-axis[1],axis[0]])
    width = abs((sides[1]-sides[0])@axis)/iod
    length = (chin-eyes.mean(0))@down/iod
    if not (1.6 < width < 3. and 1.2 < length < 2.8):
        raise ValueError('Contorno facial fuera de rango: usa una foto frontal con la cara completa')
    return np.array([width,length])


def predict_outline(recipe):
    p = np.vstack((face.on_globe(1,0.,0.),SIDES,CHIN))+face.D
    q = head_chain('01 Rostro',p,recipe)
    iod = 2*q[0,0]
    chin = q[3,2]-(BEARD_DROP if recipe.get('beard') else 0.)
    return np.array([q[1,0]-q[2,0],q[0,2]-chin])/iod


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
    q = head_chain('01 Rostro',points,recipe)
    q[[2,4]] += .97*recipe['lid_rest']*(q[-2:]-q[[2,4]])
    # Orthographic projection, averaged across symmetric features.
    return np.array([q[1,0]-q[3,0],q[2,2]-q[4,2],2*q[5,0],
                     q[0,2]-q[6,2],2*q[7,0],q[0,2]-q[8,2]])/(2*q[0,0])


def fit(recipe, cfg, locked=()):
    if recipe['finish'] != 'natural':
        raise ValueError('--fit-face requiere --finish natural')
    if recipe['face_rig'] != 'basic':
        # The controls it moves shape the head with or without the face rig. Measure with
        # the rig's lid model and keep the recipe's own rig (NPC and --rig sms2 need none).
        updated, report = fit(dict(recipe, face_rig='basic'), cfg, locked)
        return dict(updated, face_rig=recipe['face_rig']), dict(report, lid_model='basic')
    target, expressive = measurements(cfg)
    shape = outline(cfg)
    recipe = dict(recipe)
    shape_report = {}
    if shape is not None:
        recipe, shape_report = fit_outline(recipe, shape, locked)
    keys = ['eye_size','nose_width','nose_height']
    if not expressive:
        keys.extend(['lid_rest','mouth','mouth_height','midface_length'])
    keys = [k for k in keys if k not in locked]
    active = [0,2,3] if expressive else list(range(6))
    tolerance = np.array([.015,.012,.02,.02,.025,.025])
    def error(c):
        return ((predict(c)-target)/tolerance)[active]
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
    return updated, dict(expression_guard=bool(expressive), changed=changed, **shape_report)


def fit_outline(recipe, shape, locked=()):
    """Face shape, width and height from the outline, before the features.

    The eye-to-chin length leads. The width counts for less: in a selfie the sides of the
    face are some 8 cm farther from the lens than the eyes and come out narrower, and
    'face' scales the eyes with the sides, so it hardly moves this ratio. A beard hides the
    jaw: the chin then counts for less too. Each run moves the height by at most 0.1."""
    from faces import PROFILES
    tolerance = np.array([.12,.07 if recipe.get('beard') else .04])
    def error(r):
        return (predict_outline(r)-shape)/tolerance
    original = recipe
    if 'face_shape' not in locked:
        best = min(PROFILES, key=lambda name: np.linalg.norm(error(dict(recipe, face_shape=name))))
        recipe = dict(recipe, face_shape=best)
    keys = [k for k in ('face_height',) if k not in locked]
    if keys:
        x0 = np.array([recipe[k] for k in keys])
        low = np.maximum([CONTROLS[k].low for k in keys],x0-.1)
        high = np.minimum([CONTROLS[k].high for k in keys],x0+.1)
        def objective(x):
            return np.r_[error(dict(recipe, **dict(zip(keys,x)))), .5*(x-x0)/.1]
        result = least_squares(objective,x0,bounds=(low,high),max_nfev=30)
        if result.success:
            recipe = dict(recipe, **{k:round(float(x),5) for k,x in zip(keys,result.x)})
    if np.linalg.norm(error(recipe)) > np.linalg.norm(error(original)):
        recipe = original
    changed = [k for k in ('face_shape','face','face_height') if recipe[k]!=original[k]]
    return recipe, dict(changed=changed, outline=dict(photo=[round(float(v),3) for v in shape],
                                                      model=[round(float(v),3) for v in predict_outline(recipe)]))
