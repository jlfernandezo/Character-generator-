"""Triangle vs oriented box in device coordinates. No Blender dependency."""

import numpy as np


def planes(triangles, half):
    """Separating axes of each triangle and the case, including edge cross products.

    For each axis, gap is positive on separation. The maximum over the
    thirteen axes is a lower bound on clearance, negative on penetration.
    """
    edges = np.roll(triangles, -1, axis=1) - triangles
    xyz = np.broadcast_to(np.eye(3), edges.shape)
    normals = np.cross(edges[:, 0], edges[:, 1])
    cross = np.cross(edges[:, :, None], np.eye(3)).reshape(len(edges), 9, 3)
    axes = np.concatenate((xyz, normals[:, None], cross), axis=1)
    lengths = np.linalg.norm(axes, axis=2)
    axes /= np.maximum(lengths[..., None], 1e-12)
    projection = np.einsum('nij,nkj->nik', axes, triangles)
    lo, hi = projection.min(axis=2), projection.max(axis=2)
    radius = np.abs(axes) @ half
    positive = lo > -hi
    axes[~positive] *= -1
    gaps = np.maximum(lo, -hi) - radius
    gaps[lengths < 1e-12] = -np.inf
    return axes, gaps


def seat(triangles, half, clearance=0.03):
    """Seat against rear and finger edge using supporting planes (cm).

    Start at the authored pose. Keep every triangle on its own side of
    the case and solve the small translation by projecting onto halfspaces.
    Recompute the active planes around corners before declaring failure.
    """
    shift = np.zeros(3)
    for _ in range(8):
        axes, gaps = planes(triangles - shift, half)
        index = np.arange(len(gaps)), gaps.argmax(axis=1)
        n, slack = axes[index], gaps[index] - clearance
        # Move only until first contact in each direction. Bound corrections
        # even if decimation deleted a support point.
        for direction in np.eye(3)[:2]:
            speed = n @ direction
            ahead = speed > 0.1
            if ahead.any():
                step = min(0.35, max(0.0, (slack[ahead] / speed[ahead]).min()))
                shift += direction * step
                slack -= speed * step
        for _ in range(64):
            i = slack.argmin()
            if slack[i] >= -1e-6:
                if np.linalg.norm(shift) > 0.65:
                    raise ValueError('Agarre fuera del alcance del teléfono')
                return shift
            delta = slack[i] * n[i]
            shift += delta
            slack -= n @ delta
    raise ValueError('Sin espacio para la funda entre los dedos')


def reseat(triangles, half):
    """Bounded local correction along the active separating planes, in mm."""
    axes, gaps = planes(triangles, half)
    index = np.arange(len(gaps)), gaps.argmax(axis=1)
    normals, clearance = axes[index], gaps[index]
    shift = np.zeros(3)
    if clearance.min() > 0:
        return shift
    for _ in range(12):
        slack = clearance - normals @ shift
        i = slack.argmin()
        if slack[i] >= 0.2 and np.linalg.norm(shift) <= 1:
            return shift
        shift += normals[i] * (slack[i] - 0.25)
    raise ValueError('Sin margen para recolocar el teléfono desmontable')
