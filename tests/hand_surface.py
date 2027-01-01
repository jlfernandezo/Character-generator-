"""Skin topology and self-contact checks shared by Blender and Godot fixtures."""

from collections import Counter
import numpy as np
from mathutils.bvhtree import BVHTree


class HandSurface:
    def __init__(self, rest, faces, selected=None):
        _, weld = np.unique(rest, axis=0, return_inverse=True)
        weld = weld.ravel()
        self.faces = faces if selected is None else faces[selected]
        self.used, remap = np.unique(self.faces, return_inverse=True)
        self.local = remap.reshape(-1, 3)
        self.ids = [set(tri) for tri in weld[self.faces]]
        if selected is not None:

            def edges(f):
                return [tuple(sorted(pair)) for tri in weld[f] for pair in zip(tri, np.roll(tri, 1))]

            counts = Counter(edges(faces))
            assert all(counts[e] == 2 for e in edges(self.faces)), 'Borde abierto o no manifold'

    def collisions(self, points):
        tree = BVHTree.FromPolygons(points[self.used], self.local, all_triangles=True)
        return sum(i < j and self.ids[i].isdisjoint(self.ids[j]) for i, j in tree.overlap(tree))


def atlas(skin, selected):
    mesh = skin.data
    uv = np.array([t.uv[:] for t in mesh.uv_layers.active.data])
    loops = np.array([t.loops[:] for t in mesh.loop_triangles])[selected]
    corners = uv[loops]
    edges = 0.5 * (corners + np.roll(corners, 1, axis=1))
    sample = np.vstack((corners.mean(1), corners.reshape(-1, 2), edges.reshape(-1, 2)))
    maps = [n.image for n in skin.active_material.node_tree.nodes if n.type == 'TEX_IMAGE']
    result = {}
    for image in maps:
        if 'NPC_color' not in image.name and 'NPC_normal' not in image.name:
            continue
        w, h = image.size
        pixels = np.empty(w * h * 4, np.float32)
        image.pixels.foreach_get(pixels)
        q = sample * [w, h] - 0.5
        frac = q - np.floor(q)
        rgb = np.zeros((len(sample), 3))
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            x, y = np.clip(np.floor(q).astype(int) + [dx, dy], 0, [w - 1, h - 1]).T
            factor = np.prod(1 - abs(frac - [dx, dy]), axis=1)
            rgb += pixels.reshape(h, w, 4)[y, x, :3] * factor[:, None]
        if 'normal' in image.name:
            result['inverted'] = int(sum(rgb[:, 2] < 0.5))
        else:
            result['cold'] = int(sum(rgb[:, 2] > rgb[:, 0]))
            chroma = rgb / np.maximum(rgb.sum(1, keepdims=True), 1.0e-6)
            result['chroma'] = int(sum(np.max(abs(chroma - np.median(chroma, axis=0)), axis=1) > 0.09))
            result['dark'] = int(sum(rgb.sum(1) < 0.3 * np.median(rgb.sum(1))))
    print('UV', [m.name for m in maps], result, flush=True)
    return result


def transitions(path):
    with path.open('rb') as f:
        n, m = np.fromfile(f, '<u4', 2)
        rest = np.fromfile(f, '<f4', 3 * n).reshape(-1, 3)
        faces = np.fromfile(f, '<i4', m).reshape(-1, 3)
        surface = HandSurface(rest, faces)
        samples = np.fromfile(f, '<f4').reshape(-1, n, 3)
    hits = [surface.collisions(frame) for frame in samples]
    print('GODOT BLEND', path.name, len(hits), max(hits), sum(bool(x) for x in hits), flush=True)
    assert len(samples) == 128 and max(hits) == 0, hits
