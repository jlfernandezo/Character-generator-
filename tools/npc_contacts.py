"""blender -b level.blend -P tools/npc_contacts.py (before SMS2 joins)."""
from pathlib import Path
import json
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import npc_eyes

skin = bpy.data.objects["01 Rostro · Piel"].data
panel = bpy.data.objects["01 Rostro · Avellana"].data
tree = BVHTree.FromPolygons([v.co for v in skin.vertices], [tuple(f.vertices) for f in skin.polygons])
rest = np.array([v.co[:] for v in panel.vertices])
panel.calc_loop_triangles()
triangles = np.array([t.vertices[:] for t in panel.loop_triangles])


def clearances(points):
    for x, y, z in points:
        hit = tree.ray_cast(Vector((x, -2, z)), Vector((0, 1, 0)))[0]
        if hit is None:
            raise RuntimeError("Panel outside face")
        yield (hit.y-y)*1000


report = {}
for name, p in [("rest",rest), *npc_eyes.poses(rest)]:
    values = np.array(list(clearances(np.vstack((p, p[triangles].mean(1))))))
    report[name] = dict(samples=len(values), min_mm=round(values.min(),3),
                        max_mm=round(values.max(),3),
                        wrong_side=int(np.sum(values>0 if name=="blink" else values<0)))
print("CONTACT", json.dumps(report))
if any(state["wrong_side"] for state in report.values()):
    raise RuntimeError("Eye surface crosses the reduced face in a sampled pose")
