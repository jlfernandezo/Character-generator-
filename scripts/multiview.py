"""Weak-perspective triangulation of the midline from measured head turns."""
import numpy as np
from scipy.optimize import least_squares

import face
from controls import CONTROLS
from geometry import head_chain

KEYS = ('bridge_curve','tip_depth','mouth_depth','chin_depth')


def profile(recipe):
    """Forward distance from nasal root in units of eye spacing."""
    x,z = face.eye(1,np.array([0.,np.pi]))
    eyes = np.stack((x,face.gY(1,x,z),z),axis=1)
    # Centreline samples of the natural human.py surface and upper lip.
    mid = [[0.,9.374,0.],[0.,10.262,-1.84],[0.,11.238,-3.39],
           [0.,9.601,face.seam(0.)],[0.,9.376,-10.1]]
    points = np.vstack((eyes,mid))+face.D
    if recipe.get("makehuman"):
        from mh_finish import facial_surface, sculpt
        from mh_mouth import seam
        from npc_eyes import opening
        # Fit signed offsets from the actual MakeHuman root and apex.
        # Keep the neutral lip/chin probes where separate surfaces take over.
        x, z = opening(1, recipe)
        points[:2] = face.D + np.stack((x[2,[0,-1]], face.eY(1,x[2,[0,-1]],z[2,[0,-1]]),
                                       z[2,[0,-1]]), axis=1)
        points[4,2] = face.D[2]-3.55
        points[5,2] = face.D[2]+seam(0.)
        points[2:5,1] = facial_surface(np.zeros(3), points[2:5,2]-face.D[2], points[2:5,1])
        points = sculpt(points, recipe.get("smile",0.))
    q = head_chain('01 Rostro',points,recipe)
    return (q[3:,1]-q[2,1])/(2*q[:2,0].mean())


def observe(data):
    try:
        a = float(data['yaw'])
        f = data['features']
        pts = np.asarray([f['eye_left'],f['eye_right'],f['lip_gap']],float)
        p = np.asarray(data['profile'],float)
    except (KeyError,ValueError,TypeError) as exc:
        raise ValueError('Regenera las referencias con detect_face.py y --yaw') from exc
    if (p.shape != (5,2) or pts.shape != (3,2,2) or not np.isfinite(p).all()
            or not np.isfinite(pts).all() or (p<0).any() or (pts<0).any()
            or not (a==0 or 20<=abs(a)<=45)):
        raise ValueError('Puntos o ángulo de vista inválidos')
    # Eye corners are more stable than pupils when the subject looks at the camera.
    left,right = pts[:2].mean(axis=1)
    axis = right-left
    if axis[0]<20 or abs(axis[1])>.5*axis[0]:
        raise ValueError('Revisa la resolución y la inclinación de la cabeza')
    basis = np.array([axis,[-axis[1],axis[0]]])/(axis@axis)
    u,v = ((p-p[0]) @ basis.T).T
    angle = np.radians(a)
    gap = np.linalg.norm(pts[2,0]-pts[2,1])*np.cos(angle)/np.linalg.norm(axis)
    if not np.all(np.diff(v) > 0) or gap > .055:
        raise ValueError('Usa vistas del rostro completo con la boca cerrada')
    return np.tan(angle), u[1:], v[1:]*np.cos(angle)


def triangulate(front, views):
    if not 1 <= len(views) <= 2:
        raise ValueError('Añade una o dos vistas oblicuas')
    angle,x,z = observe(front)
    if angle or abs(x[1])>.11:
        raise ValueError('La primera referencia debe ser frontal')
    slopes, shifts = [], []
    for item in views:
        slope,u,v = observe(item)
        if not slope or (slopes and slopes[0]*slope>0):
            raise ValueError('Usa giros hacia lados distintos y diferentes de cero')
        if (u[1]-x[1])/slope < .07 or np.max(abs(v-z))>.25:
            raise ValueError('Revisa el signo del giro y la coherencia entre vistas')
        slopes.append(slope)
        shifts.append(u-x)
    # Subtract the frontal asymmetry, then solve dx = depth * tan(yaw).
    slopes = np.array(slopes)
    depths = np.array(shifts)/slopes[:,None]
    if np.max(np.ptp(depths,axis=0))>.22:
        raise ValueError('Las vistas laterales discrepan demasiado')
    return np.average(depths,axis=0,weights=slopes**2)


def fit(recipe, front, views, locked=(), calibration=None):
    target = triangulate(front,views)
    before = profile(recipe)
    if calibration is not None:
        if len(calibration) != len(views)+1:
            raise ValueError('Falta una referencia de calibración por vista')
        baseline = triangulate(calibration[0],calibration[1:])
        if any(a['yaw'] != b['yaw'] for a,b in zip(views,calibration[1:])):
            raise ValueError('Los giros de calibración deben coincidir en ángulo y orden')
        # Cancel detector bias by comparing measurements of a known render.
        target = before + target - baseline
    return fit_depths(recipe, target, locked, 1+len(views), calibration is not None)


def fit_depths(recipe, depths, locked, count, calibrated=False):
    target = np.array(depths, dtype=float, copy=True)
    if target.shape != (4,) or not np.isfinite(target).all():
        raise ValueError('Profundidades inválidas')
    before = profile(recipe)
    if not calibrated:
        # A displaced nasal-root detection shifts all four depths together.
        # Compensate only large common shifts, preserving small depth edits.
        offset = np.median(target-before)
        target -= offset-np.clip(offset,-.035,.035)
    # The chin is farthest from the eye line. Small roll errors and beards
    # easily move it by a few pixels. Preserve the original for weak signals.
    keys = [k for k in KEYS if k not in locked and
            (k != 'chin_depth' or abs(target[-1]-before[-1]) > .04)]
    initial = np.array([recipe[k] for k in keys])
    updated = recipe.copy()
    if keys:
        lo = np.maximum([CONTROLS[k].low for k in keys],initial-.075)
        hi = np.minimum([CONTROLS[k].high for k in keys],initial+.075)
        def residual(x):
            pred = profile(dict(recipe,**dict(zip(keys,x))))
            return np.r_[(pred-target)/.035,(x-initial)/.075]
        result = least_squares(residual,initial,bounds=(lo,hi),loss='soft_l1')
        if result.success:
            updated.update({k:round(float(v),5) for k,v in zip(keys,result.x)})
    if np.linalg.norm(profile(updated)-target)>np.linalg.norm(before-target):
        updated = recipe.copy()
    return updated, dict(views=count,calibrated=calibrated,
                         changed=[k for k in keys if updated[k]!=recipe[k]])
