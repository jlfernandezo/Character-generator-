"""Offline fit of SMS2's detachable phone to an open hand. Units here are mm."""

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from scipy.interpolate import CubicSpline

from mobile_motion import interaction
from phone_contact import planes, reseat


def fit_dynamic(c):
    rest = c.rest[c.indices, :3, :3]
    center, frame = c.center.copy(), c.frame.copy()
    half = c.half * 1000
    labels = np.full(len(c.xyz), -1)
    for j, i in enumerate(c.indices):
        labels[c.owner == i] = j
    tip = labels == 14
    groups = [labels == j for j in (1, 4, 7, 10, -1)]
    if not tip.any() or not all(g.any() for g in groups):
        raise ValueError('Faltan superficies de contacto')
    # Preblend constant terms of the skinning equation. The optimizer
    # evaluates thousands of candidate poses, never on a running NPC.
    w = np.zeros((len(c.nodes), len(c.xyz), 4))
    for j in range(4):
        w[c.bones[:, j], np.arange(len(c.xyz))] += c.xyz * c.weights[:, j, None]
    w = np.einsum('ijk,ink->ijn', c.inverse, w)
    fixed = np.setdiff1d(np.arange(len(c.nodes)), c.indices)
    other = np.einsum('ijk,ikn->jn', (c.inverse[c.hand] @ np.linalg.inv(c.inverse))[fixed], w[fixed])
    w = w[c.indices].reshape(60, -1)

    def rotations(a):
        return rest @ Rotation.from_rotvec(a[6:].reshape(-1, 3), degrees=True).as_matrix()

    def points(a):
        c.frame = frame @ Rotation.from_rotvec(a[3:6], degrees=True).as_matrix()
        c.center = center + frame @ a[:3] * 0.001
        m = c.rest[c.indices].copy()
        m[:, :3, :3] = rotations(a)
        m[1::3] = m[::3] @ m[1::3]
        m[2::3] = m[1::3] @ m[2::3]
        p = (m.transpose(1, 0, 2).reshape(4, 60) @ w + other).T[:, :3]
        return (p - c.center) @ c.frame * 1000

    def collision(p, faces):
        # Conservatively keep each entire triangle outside at least one face.
        a, b, d = p[faces.T]
        lo = np.minimum(np.minimum(a, b), d)
        hi = np.maximum(np.maximum(a, b), d)
        q = np.maximum(-hi, lo) - half
        return np.minimum(np.maximum(np.maximum(q[:, 0], q[:, 1]), q[:, 2]) - 0.45, 0)

    # Initial diagonal across palm; extension and abduction at each MCP.
    seed = np.array(
        [-21, 3, -20, -15, -15, -24]
        + [5, 0, 10, 14, 0, 0, 0, 0, 0] * 3
        + [-10, 0, 0, -15, 0, 0, -10, 0, 0, 0, 30, 10, -24, 0, -16, -10, 0, 0],
        float,
    )
    reg = np.array(
        [0.17, 0.3, 0.18, 0.15, 0.15, 0.15]
        + [0.07, 0.3, 0.12, 0.08, 0.7, 0.7, 0.08, 0.7, 0.7] * 4
        + [0.1, 0.1, 0.1, 0.06, 0.4, 0.18, 0.06, 0.4, 0.4]
    )

    def cost(a):
        p = points(a)
        d = (abs(p) - half).max(axis=1)
        t = p[tip]
        return np.r_[
            a * reg,
            collision(p, c.faces) * 5,
            [(d[g].min() - 0.7) * 2 for g in groups],
            (t.mean(0) - [15, -14, -10]) * 0.65,
            (-t[:, 1].max() - half[1] - 0.6) * 3,
        ]

    grip = least_squares(cost, seed, max_nfev=50, ftol=1e-5).x
    # Curl around the far edge without changing the palm seat.
    for j in (0, 3, 6, 9):
        chain = slice(6 + 3 * j, 15 + 3 * j)
        a = grip.copy()
        own = c.faces[((labels[c.faces] >= j) & (labels[c.faces] < j + 3)).any(1)]
        distal = labels == j + 2

        def wrap(angles):
            a[chain] = angles
            p = points(a)
            t = p[distal]
            return np.r_[
                (angles - grip[chain]) * reg[chain],
                collision(p, own) * 8,
                (t.mean(0) - [-42, -10, -24 + 7 * j]) * [0.6, 0.6, 0.45],
                ((abs(t) - half).max(1).min() - 0.7) * 1.2,
            ]

        start = a[chain].copy()
        start[3] = -55
        start[6] = -35
        lo = np.array([-75, -12, -23, -88, -4, -4, -60, -4, -4])
        hi = np.array([27, 12, 23, 24, 4, 4, 10, 4, 4])
        if j == 0:
            start = grip[chain].copy()
        proposal = least_squares(wrap, np.clip(start, lo, hi), bounds=(lo, hi), max_nfev=50).x
        a[chain] = proposal
        if collision(points(a), own).min() > -0.25:
            grip[chain] = proposal
    # Independent curls can overlap their neighbours. Solve abduction and
    # flexion together in the phone frame, retaining the original seat.
    # Along the long axis, pads are ordered from index to little finger.

    p = points(grip)
    pairs = []
    for j in (0, 3, 6):
        left, right = [np.flatnonzero((labels >= k) & (labels < k + 3)) for k in (j, j + 3)]
        near = cKDTree(p[left]).sparse_distance_matrix(cKDTree(p[right]), 20, output_type='coo_matrix')
        u, v = left[near.row], right[near.col]
        keep = (labels[u] != j) | (labels[v] != j + 3)
        pairs.extend(zip(u[keep], v[keep]))
    if pairs:
        u, v = np.array(pairs).T
        a = grip.copy()

        def separate(x):
            a[6:42] = x
            p = points(a)
            delta = p[v] - p[u]
            gap = delta[:, 2] + 0.3 * np.linalg.norm(delta[:, :2], axis=1)
            return np.r_[
                (x - grip[6:42]) * reg[6:42],
                collision(p, c.faces) * 10,
                np.minimum(gap - 4.0, 0) * 2,
                [((abs(p[labels == j]) - half).max(1).min() - 0.7) * 2 for j in (2, 5, 8, 11)],
            ]

        lower = np.tile(lo, 4)
        upper = np.tile(hi, 4)
        initial = np.clip(grip[6:42], lower, upper)
        grip[6:42] = least_squares(separate, initial, bounds=(lower, upper), max_nfev=40, ftol=1e-5).x
    # The joint solve can pin a proximal phalanx against its angle limit.
    # Re-seat the case against fixed supporting fingers before fitting
    # the moving thumb. Keep this correction below one millimetre.
    stationary = c.faces[(labels[c.faces] < 12).all(axis=1)]
    shift = reseat(points(grip)[stationary], half)
    grip[:3] += frame.T @ c.frame @ shift
    ref = points(grip)[tip].mean(0)
    moving = c.faces[(labels[c.faces] >= 12).any(axis=1)]

    def thumb(z, gap):
        a = grip.copy()

        def objective(angles):
            a[-9:] = angles
            p = points(a)
            t = p[tip]
            return np.r_[
                (angles - grip[-9:]) * reg[-9:],
                collision(p, moving) * 8,
                (t.mean(0) - [min(21, ref[0]), ref[1] - gap, z]) * [0.6, 0.1, 1],
                (-t[:, 1].max() - half[1] - gap) * 5,
            ]

        return least_squares(objective, grip[-9:], max_nfev=35).x

    positions = np.linspace(-12, 12, 5)
    press = CubicSpline(positions, [thumb(ref[2] + z, 0.7) for z in positions])
    hover = thumb(ref[2], 5.0)

    def gesture(phase):
        sweep, touch = interaction(1 + 144 * phase)
        a = grip.copy()
        a[-9:] = hover + touch * (press((sweep - 5.5) * 24 / 35) - hover)
        return rotations(a)

    for phase in np.linspace(0, 1, 145)[45:110]:
        p = c.skin(gesture(phase))
        if planes(p[c.faces], c.half)[1].max(1).min() <= 0:
            raise ValueError('Agarre dinámico sin separación suficiente')
    return gesture
