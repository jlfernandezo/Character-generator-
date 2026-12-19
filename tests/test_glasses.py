"""Procedural glasses: part of the head, in front of the eyes, and nothing else changes."""
import argparse
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import types
import create
import geometry
# rig.py runs inside Blender; its weight rules are plain NumPy.
stubs = [name for name in ('bpy', 'mathutils') if name not in sys.modules]
for name in stubs:
    sys.modules[name] = types.ModuleType(name)
    sys.modules[name].Vector = sys.modules[name].Matrix = sys.modules[name].Quaternion = object
import rig
for name in stubs:
    del sys.modules[name]


def surfaces(**kw):
    out = {}
    for s, k, v, f in geometry.surfaces({**create.DEFAULT, **kw}, 10000):
        out.setdefault((s, k), []).append(v)
    return {key: np.concatenate(v) for key, v in out.items()}


class Glasses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plain = surfaces()
        cls.worn = surfaces(glasses=True, face_shape='long', face=1.06)

    def test_only_the_frame_is_added(self):
        self.assertEqual(set(self.worn)-set(surfaces(face_shape='long', face=1.06)), {('12 Lentes', 'Montura')})
        self.assertNotIn(('12 Lentes', 'Montura'), self.plain)

    def test_frame_sits_in_front_of_the_eyes(self):
        frame = self.worn[('12 Lentes', 'Montura')]
        iris = self.worn[('01 Rostro', 'Avellana')]
        self.assertGreater(frame[:, 1].max()-iris[:, 1].max(), .8)
        self.assertLess(abs(np.median(frame[frame[:, 1] > iris[:, 1].max()][:, 2])-iris[:, 2].mean()), 1.5)
        skin = self.worn[('01 Rostro', 'Piel')]
        from scipy.spatial import cKDTree
        self.assertGreater(cKDTree(skin).query(frame)[0].min(), .05)

    def test_head_weights_and_recipe(self):
        self.assertEqual(rig.weights('12 Lentes', np.zeros((3, 3)), {}).keys(), {'Head'})
        options = dict(base=None, preset='mateo', accessories=None)
        options.update({key: None for key in create.DEFAULT})
        with self.assertRaises(ValueError):
            create.recipe(argparse.Namespace(**dict(options, glasses=True, glasses_color='azul')))
        self.assertEqual(create.recipe(argparse.Namespace(**dict(options, glasses_color='#3D5878')))['glasses_color'], '3d5878')


if __name__ == '__main__':
    unittest.main()
