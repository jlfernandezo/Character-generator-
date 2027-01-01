"""MakeHuman material pass on the existing UV islands. Blender + NumPy."""

import numpy as np
import npc_skin
from textile_finish import is_fabric


def smooth(x):
    u = np.clip(x, 0, 1)
    return u * u * (3 - 2 * u)


def sample(img, x, y):
    h, w = img.shape[:2]
    return img[np.clip(y, 0, h - 1).astype(int), np.clip(x, 0, w - 1).astype(int)]


def shade(pack, pts, old):
    x, y, z = pts.T
    u = abs(x)
    # Registration of the MakeHuman face crop in millimetres around the eyes.
    row = np.interp(
        z,
        [-120, -94, -70, -62, -55, -39, -31, 0, 20, 100],
        [1319, 1195, 1086, 1013, 953, 862, 829, 612, 492, 0],
    )
    col = 500 - x * (5.94 + 0.57 * np.exp(-(((z + 62) / 14) ** 2)))
    pigment = sample(pack["tone"], col * 0.55, row * 0.55) / 128
    base = pack["skin"] / 255
    target = base * np.clip(1 + 1.18 * (pigment - 1), 0.38, 1.29)
    alpha = (
        smooth((69 - u) / 17)
        * smooth((z + 101) / 22)
        * smooth((80 - z) / 31)
        * smooth((44 - y) / 29)
    )
    alpha *= 1 - smooth(3 * np.exp(-(((u - 32) / 18) ** 4) - (z / 8) ** 4))
    lip = np.exp(-((x / 29) ** 6) - ((z + 62) / 9) ** 6)
    if "photo" in pack:
        # The photo and the neutral skin have different mouth widths. Avoid
        # transferring either set of fixed dimples beside the lip corners.
        jaw = (
            smooth((u - 12) / 12)
            * smooth((65 - u) / 18)
            * smooth((-z - 24) / 21)
            * smooth((z + 98) / 25)
        )
        neutral = base * (1 + 0.38 * (pigment - 1))
        target += (neutral - target) * jaw[:, None]
        axis, down, origin = pack["axis"], pack["down"], pack["origin"]
        heights = (
            (np.array([pack["mouth"], pack["nose"]]) - origin) @ down / (axis @ axis)
        )
        h = np.interp(
            z, [-110, -62, -39, 0, 80], [heights[0] + 1.42, *heights, 0, -2.4]
        )
        q = origin + x[:, None] * axis / 32 + h[:, None] * down
        rgba = sample(pack["photo"], *q.T) / 255
        visibility = rgba[:, 3] * float(pack["strength"]) * smooth((22 - z) / 13)
        # Feather the oblique cheeks before the frontal projection reaches hair.
        visibility *= smooth((55 - u) / 16)
        visibility *= 1 - np.exp(-(((u - 32) / 23) ** 6) - (z / 13) ** 4)
        # Retain pores and colour variation while removing the broad bands of
        # light and shade. Lighting of the cheek should follow the 3D surface.
        detail = sample(pack["photo_detail"], *q.T) / 255
        transfer = (rgba[:, :3] - target) * (1 - jaw[:, None]) + detail * jaw[:, None]
        target += transfer * visibility[:, None] * 0.78
    # Preserve the local procedural complexion and suppress the neutral
    # tile's second lip silhouette. A photo keeps its original transfer strength.
    blend = .83 - .34*lip if "photo" in pack else .67 - .58*lip
    return np.clip(old + (target - old) * (blend * alpha)[:, None], 0, 1)


def expression_lines(pts, maturity):
    """Soft relief in millimetres relative to eye spacing, never on the scalp."""
    x, y, z = pts.T
    u = abs(x)
    fade = smooth((32-y)/20)
    fan = np.exp(-((u-52)/7)**2) * smooth((u-45)/6)
    folds = sum(np.exp(-((z+1+a*(u-44)) / 1.08)**2) for a in (.08, .47, .87))
    brow = np.exp(-(x/32)**4)
    furrows = sum(np.exp(-((z-h+.003*x*x+.59*np.sin(x/6+h))/1.20)**2)
                  for h in (31, 37, 44))
    return maturity * fade * (fan*folds + .58*brow*furrows)


def missing_skin_samples(size, xyz, uv, triangles, covered):
    """Seed the nearest texel when a face island falls between pixel centres."""
    xy = np.clip((uv[triangles].mean(axis=1) * size).astype(int), 0, size - 1)
    ids, first = np.unique(xy[:, 1] * size + xy[:, 0], return_index=True)
    missing = ~np.isin(ids, covered)
    return ids[missing], xyz[triangles[first[missing]]].mean(axis=1)


def textile(material, bottom, top):
    # Map a mesh material and recipe to swatch, pitch, contrast and roughness.
    if material == "Chino":
        if bottom == "jeans":
            return "denim", 1360, .085, .79
        if bottom == "cargo":
            return "cargo", 1170, .071, .82
        return "wool", 1600, .052, .86
    if material == "Alta visibilidad":
        return "mesh", 1830, .048, .65
    if material == "Bufanda":
        return "knit", 1040, .125, .94
    if material == "Puños" or (material == "Algodón" and top == "turtleneck"):
        return "knit", 1650, .073, .88
    if material == "Algodón":
        return "jersey", 1580, .063, .81
    if material == "Lona índigo":
        return "cargo", 1460, .07, .76
    return "wool", 1290, .084, .91


def complete_face(size, xyz, uv, triangles, covered, positions, eyes, *layers):
    """Fill subpixel islands from the nearest covered skin in 3D, across UV cuts."""
    # A long sliver may run parallel to the texel rows without ever
    # covering a centre. Seed the length, not just its midpoint.
    extra, q = missing_skin_samples(size, xyz, uv, triangles, covered)
    charts = uv[triangles]*size
    a, b, c = charts.transpose(1,0,2)
    ab, ac = b-a, c-a
    area2 = abs(ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0])
    widths = np.max(np.linalg.norm(charts-np.roll(charts,1,axis=1), axis=2), axis=1)
    narrow = (area2 < widths) & (widths > 2)
    if narrow.any():
        edges = triangles[narrow]
        # Interpolate along the longest edge, inset towards the centre.
        ids = np.linalg.norm(uv[edges]-uv[np.roll(edges,1,axis=1)],axis=2).argmax(1)
        steps = np.ceil(widths[narrow]).astype(int)
        index = np.repeat(np.arange(len(edges)), steps)
        t = (np.arange(len(index)) - (np.cumsum(steps)-steps)[index] + .5)/steps[index]
        def inset(field):
            start = field[edges[np.arange(len(edges)),ids]]
            end = field[edges[np.arange(len(edges)),ids-1]]
            path = start[index]+t[:,None]*(end-start)[index]
            return .93*path+.07*field[edges].mean(1)[index]
        xy = np.clip((inset(uv)*size).astype(int), 0, size-1)
        points = np.vstack((q, inset(xyz)))
        extra, first = np.unique(np.r_[extra, xy[:,1]*size+xy[:,0]], return_index=True)
        missing = ~np.isin(extra, covered)
        extra, q = extra[missing], points[first[missing]]
    centers = eyes.reshape(2, -1, 3).mean(1)
    span = np.linalg.norm(centers[0] - centers[1])
    x,y,z = ((q-centers.mean(0))/span).T
    # Include the narrow islands under the ear and along the jaw. Their
    # centres often sit behind the outer canthus after 8k simplification.
    front = (abs(x)<1.55) & (y<2.35) & (z>-2.3) & (z<1.)
    # Work in small batches to bound memory even with fragmented UVs.
    dest = extra[front]
    q = q[front]
    for i in range(0, len(dest), 8):
        local = q[i:i+8]
        d = np.sum((local[:, None, :] - positions)**2, axis=2)
        near = d.argmin(1)
        ids = covered[near]
        for layer in layers:
            layer[dest[i:i+8]] = layer[ids]
    return np.concatenate((covered,dest))


def finish(pack, size, objects, key, face, eyes, albedo, roughness, normal=None, ao=None):
    centers = eyes.reshape(2, -1, 3).mean(1)
    scale = 64 / np.linalg.norm(centers[0] - centers[1])
    import mh_mouth

    fabrics = {k: pack[k] for k in ("cargo", "knit", "wool", "denim", "mesh", "jersey")}
    face_ids = None
    for ob in objects:
        material = key(ob)[1]
        lip = material in ("Labio", "Bermellón")
        if ob != face and not lip and not is_fabric(material):
            continue
        mesh = ob.data
        mesh.calc_loop_triangles()
        coords = np.array([ob.matrix_world @ v.co for v in mesh.vertices])
        xyz = coords[[loop.vertex_index for loop in mesh.loops]]
        uv = np.array([entry.uv[:] for entry in mesh.uv_layers["NPC"].data])
        tris = np.array([tuple(t.loops) for t in mesh.loop_triangles])
        if lip:
            # Use the original grid parameters, independent of the chart packing,
            # jaw proportions, turn of the smile or skin colour.
            t, f = mh_mouth.parameters()
            if len(coords) != t.size:
                raise ValueError("Malla de labios reducida antes del horneado")
            params = np.column_stack((t.ravel(), f.ravel()))
            xyz = params[[loop.vertex_index for loop in mesh.loops]]
        ids, p = npc_skin.samples(size, xyz, uv, tris)
        if not len(ids):
            continue
        if lip:
            albedo[ids, :3] = mh_mouth.pigment(
                *p.T, pack["skin"] / 255, material == "Labio"
            )
            roughness[ids] = 0.52 + 0.10 * p[:, 1]
            npc_skin.extend(size, ids, albedo, roughness)
        elif ob == face:
            pts = (p - centers.mean(0)) * scale
            albedo[ids, :3] = shade(pack, pts, albedo[ids, :3])
            lines = expression_lines(pts, float(pack.get("maturity", .16)))
            albedo[ids, :3] *= 1 - .105*lines[:,None]
            roughness[ids] = np.clip(roughness[ids] + .075*lines, .34, .84)
            maps = [layer for layer in (albedo, roughness, normal, ao) if layer is not None]
            face_ids = complete_face(size, xyz, uv, tris, ids, p, eyes, *maps) if size <= 1024 else ids
            npc_skin.extend(size, face_ids, *maps)
        else:
            name, pitch, contrast, matte = textile(material, str(pack["bottom"]), str(pack["top"]))
            cloth = fabrics[name]
            x, y, z = p.T
            # Mirrored repeats avoid a hard cut at the texture boundary.
            u, v = pitch*(x+.67*y), pitch*(z+.17*y)
            grain = (sample(cloth, abs(u%478-239), abs(v%478-239))-128)/40
            if name == "denim":
                grain += .42*np.sin(1.2*(u+v))
            if material == "Bufanda":
                grain += .51*np.cos(1.45*u+.3*np.sin(.9*v))
            albedo[ids, :3] = np.clip(
                albedo[ids, :3] * (1 + contrast * grain[:, None]), 0, 1
            )
            roughness[ids] = np.clip(matte + .032*grain, .54, .98)
    return face_ids
