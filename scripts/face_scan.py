"""Local multi-photo fit. Coordinates are image pixels, z positive away from camera."""
import numpy as np

# Fixed tissue around the eyes, nose, cheeks and forehead. Avoid pupils, lips
# and the silhouette when estimating camera pose.
ANCHORS = [33, 133, 362, 263, 130, 359, 168, 6, 197, 195, 5, 4, 2, 98, 327,
           50, 280, 101, 330, 117, 346, 123, 352, 151, 108, 337, 9, 127, 356]
MID = [168, 195, 4, 13, 199]


def _cloud(points):
    p = np.asarray(points, float)
    if p.shape != (478, 3) or not np.isfinite(p).all():
        raise ValueError('Detección 3D incompleta')
    centers = p[[33, 133, 362, 263]].reshape(2, 2, 3).mean(1)
    span = np.linalg.norm(centers[1]-centers[0])
    if span < 40 or np.linalg.norm(p[13]-p[14]) > .07*span:
        raise ValueError('Usa fotos nítidas con la boca cerrada')
    return p, span


def _camera(front, view, span):
    """Robust similarity mapping frontal coordinates to a second camera."""
    x, y = front[ANCHORS], view[ANCHORS]
    weights = np.ones(len(x))
    for _ in range(5):
        a, b = (np.average(t, axis=0, weights=weights) for t in (x, y))
        u, _, vt = np.linalg.svd(((x-a)*weights[:, None]).T @ (y-b))
        rot = u @ np.diag([1., 1., np.linalg.det(u @ vt)]) @ vt
        pred = (x-a) @ rot
        scale = np.sum(weights[:, None]*pred*(y-b))/np.sum(weights[:, None]*pred**2)
        if not scale > 0:
            raise ValueError('Vista degenerada')
        error = np.linalg.norm(pred*scale-(y-b), axis=1)/(scale*span)
        weights = 1/(1+(error/.08)**2)
    yaw = np.degrees(np.arctan2(-rot[2, 0], rot[2, 2]))
    if np.median(error) > .16 or abs(yaw) > 75 or abs(rot[2, 1]) > .55:
        raise ValueError('Vista incompatible o demasiado inclinada')
    # z helps register cameras, but only actual image pixels constrain the fit.
    return rot[:, :2], ((view-b)/scale)[:, :2]+a @ rot[:, :2], yaw


def reconstruct(points, others):
    """Solve independent 3D positions by iteratively reweighted reprojection."""
    front, span = _cloud(points)
    if abs(front[33, 2]-front[263, 2]) > .4*span:
        raise ValueError('La primera foto debe ser frontal')
    if not 1 <= len(others) <= 11:
        raise ValueError('Usa entre dos y doce fotos en total')
    cameras = [(np.eye(3)[:, :2], front[:, :2], 0.)]
    for item in others:
        view, _ = _cloud(item)
        cam = _camera(front, view, span)
        if abs(cam[2]) >= 10 and all(abs(cam[2]-c[2]) >= .5 for c in cameras):
            cameras.append(cam)
    if not any(abs(cam[2]) >= 18 for cam in cameras):
        raise ValueError('Añade un giro lateral de al menos 18 grados')
    result = front.copy()
    for _ in range(6):
        # Weak depth prior stabilises narrow baselines and occluded features.
        prior = np.diag([.02, .02, .08])
        lhs = np.tile(prior, (len(front), 1, 1))
        rhs = front @ prior
        for axes, pixels, yaw in cameras:
            err = np.linalg.norm(result @ axes-pixels, axis=1)/span
            weight = 1.5 if not yaw else 1/(1+(err/.07)**2)
            w = np.broadcast_to(weight, err.shape)
            lhs += w[:, None, None]*(axes @ axes.T)
            rhs += w[:, None]*(pixels @ axes.T)
        result = np.linalg.solve(lhs, rhs[..., None])[..., 0]
    depths = (result[168, 2]-result[MID[1:], 2])/span
    if not .05 < depths[1] < .65 or np.max(abs(depths)) > .85:
        raise ValueError('Profundidades incoherentes entre fotos')
    return result[:, :2], dict(yaws=[round(float(c[2]), 1) for c in cameras],
                               depths=depths.tolist(), skipped=len(others)+1-len(cameras))


def apply_scan(recipe, front, locked=()):
    import fit_face
    import multiview
    try:
        scan = front['scan']
        cfg = scan['fit']
        angles = np.asarray(scan['yaws'], float)
        depths = np.asarray(scan['depths'], float)
        skipped = scan['skipped']
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError('Referencia multivista incompleta') from exc
    if (not isinstance(cfg, dict) or angles.ndim != 1 or not 2 <= len(angles) <= 12 or angles[0] != 0
            or not np.isfinite(angles).all() or not 18 <= max(abs(angles)) <= 75
            or type(skipped) is not int or not 0 <= skipped <= 12-len(angles)
            or depths.shape != (4,) or not np.isfinite(depths).all()
            or max(abs(depths)) > .85 or not .05 < depths[1] < .65):
        raise ValueError('Referencia multivista inválida')
    # Keep frontal beard estimate and avoid baking a blink into the recipe.
    if isinstance(front.get('outline'), dict) and 'beard_below' in front['outline']:
        if not isinstance(cfg.get('outline'), dict):
            raise ValueError('Contorno multivista incompleto')
        cfg = dict(cfg, outline=dict(cfg['outline'], beard_below=front['outline']['beard_below']))
    updated, report = fit_face.fit(recipe, cfg, locked, guard_blink=True)
    updated, depth = multiview.fit_depths(updated, depths, locked, len(angles))
    report.update(depth=depth, skipped=skipped)
    return updated, report
