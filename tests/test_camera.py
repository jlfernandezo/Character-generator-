"""Cámara réflex colgada al cuello: medidas de una DSLR, empuñadura a la derecha y fuera de la ropa."""
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import types
import create
import geometry
# rig.py corre en Blender; sus reglas de pesos son NumPy
stubs = [name for name in ('bpy', 'mathutils') if name not in sys.modules]
for name in stubs:
    sys.modules[name] = types.ModuleType(name)
    sys.modules[name].Vector = sys.modules[name].Matrix = sys.modules[name].Quaternion = object
import rig
for name in stubs:
    del sys.modules[name]


def surfaces(**kw):
    out = {}
    for s, k, v, f in geometry.surfaces({**create.DEFAULT, **kw}, 100000):
        out.setdefault((s, k), []).append(v)
    return {key: np.concatenate(v) for key, v in out.items()}


class Camera(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.base = surfaces()
        cls.worn = surfaces(camera=True)
        cls.body = np.concatenate([v for (s, k), v in cls.worn.items() if s == 'ACC/camera/UpperChest/body'])

    def test_only_the_camera_is_added(self):
        added = {s for s, k in set(self.worn)-set(self.base)}
        self.assertEqual(added, {'ACC/camera/UpperChest/body', 'ACC/camera/UpperChest/neck1', 'ACC/camera/UpperChest/neck-1'})
        for key in self.base:
            np.testing.assert_array_equal(self.base[key], self.worn[key], str(key))

    def test_dslr_size(self):
        size = np.ptp(self.body, axis=0)
        self.assertAlmostEqual(size[0], 13.5, delta=1.0)          # ancho con los ojales
        self.assertGreater(size[1], 12.0)                         # cuerpo y objetivo 18-55
        lens = self.worn[('ACC/camera/UpperChest/body', 'Lente')]
        self.assertAlmostEqual(np.ptp(lens[lens[:, 1] > lens[:, 1].mean()][:, 0]), 5.2, delta=.6)

    def test_grip_on_the_right(self):
        grip = self.worn[('ACC/camera/UpperChest/body', 'Goma texturada')]
        grip = grip[grip[:, 1] < self.body[:, 1].min()+6]          # sin los anillos del objetivo
        self.assertLess(np.median(grip[:, 0]), 0)                 # la derecha del personaje es -X

    def test_hangs_on_the_chest_over_the_clothes(self):
        from scipy.spatial import cKDTree
        z = self.body[:, 2]
        self.assertTrue(105 < z.min() and z.max() < 128)
        cloth = np.concatenate([v for (s, k), v in self.worn.items() if s[:2] in ('04', '05', '06')])
        inside = cKDTree(cloth).query(self.body)[0]
        self.assertGreater(inside.min(), .2)
        neck = self.worn[('04 Cuello', 'Piel')]
        for side in ('neck1', 'neck-1'):
            strap = self.worn[('ACC/camera/UpperChest/'+side, 'Correa')]
            self.assertGreater(cKDTree(neck).query(strap)[0].min(), .3)
            self.assertGreater(strap[:, 2].max(), 148)            # pasa por detrás del cuello
            self.assertLess(np.abs(strap[:, 0]).max(), 16)       # junto al cuello, no sobre los hombros

    def test_weights(self):
        w = rig.weights('ACC/camera/UpperChest/body', self.body, None)
        self.assertEqual(set(w), {'UpperChest'})


if __name__ == '__main__':
    unittest.main()
