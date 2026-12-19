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


class Wearables(unittest.TestCase):
    """Headphones, face mask and scarf: only their pieces, never through skin or hair."""

    @classmethod
    def setUpClass(cls):
        cls.base = surfaces(outfit_marker=None) if False else surfaces()
        cls.worn = surfaces(headphones=True, mask=True, scarf=True, beard=True, beard_volume=.6)

    def test_pieces(self):
        added = set(self.worn)-set(surfaces(beard=True, beard_volume=.6))
        self.assertEqual(added, {('12 Audífonos', 'Carcasa'), ('12 Audífonos', 'Almohadilla'),
                                 ('12 Mascarilla', 'Mascarilla'), ('12 Mascarilla', 'Elástico'),
                                 ('06 Bufanda', 'Bufanda')})

    def test_clear_of_skin_and_hair(self):
        from scipy.spatial import cKDTree
        skin = cKDTree(self.worn[('01 Rostro', 'Piel')])
        hair = cKDTree(np.concatenate([v for k, v in self.worn.items() if k[0].startswith('03')]))
        neck = cKDTree(self.worn[('04 Cuello', 'Piel')])
        for key in (('12 Audífonos', 'Carcasa'), ('12 Audífonos', 'Almohadilla'), ('12 Mascarilla', 'Mascarilla')):
            self.assertGreater(skin.query(self.worn[key])[0].min(), .1, key)
        self.assertGreater(hair.query(self.worn[('12 Audífonos', 'Carcasa')])[0].min(), .1)
        self.assertGreater(neck.query(self.worn[('06 Bufanda', 'Bufanda')])[0].min(), .3)

    def test_mask_covers_nose_and_mouth(self):
        from scipy.interpolate import griddata
        mask = self.worn[('12 Mascarilla', 'Mascarilla')]
        skin = self.worn[('01 Rostro', 'Piel')]
        inside = ((skin[:, 0] > mask[:, 0].min()+.3) & (skin[:, 0] < mask[:, 0].max()-.3)
                  & (skin[:, 2] > mask[:, 2].min()+.3) & (skin[:, 2] < mask[:, 2].max()-.3))
        front = griddata(mask[:, [0, 2]], mask[:, 1], skin[inside][:, [0, 2]])
        self.assertFalse(np.nansum(skin[inside][:, 1] > front))

    def test_colours(self):
        options = dict(base=None, preset='mateo', accessories=None)
        options.update({key: None for key in create.DEFAULT})
        for key in ('headphones_color', 'mask_color', 'scarf_color'):
            with self.assertRaises(ValueError):
                create.recipe(argparse.Namespace(**dict(options, **{key: 'rojo'})))


class LimbJoins(unittest.TestCase):
    """Weights at the joins: the torso of a garment follows the shoulder, hinges fold inward."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT/'tests'))
        from test_joints import character
        cls.bones, _, _ = character()

    def test_torso_follows_the_shoulder(self):
        sh = self.bones['LeftUpperArm'][0]
        pts = np.array([[sh[0]-1, 2., sh[2]-3], [0., 10., 120.], [sh[0]-3, 0., sh[2]-25]])
        w = rig.weights('05 Polera', pts, self.bones)
        total = sum(w.values())
        np.testing.assert_allclose(total, 1, atol=1e-6)
        self.assertGreater(w['LeftShoulder'][0]+w['LeftUpperArm'][0], .5)
        self.assertEqual(w.get('LeftShoulder')[1]+w.get('LeftUpperArm')[1], 0)
        self.assertEqual(w.get('LeftShoulder')[2], 0)

    def test_hinges_fold_inward(self):
        el = self.bones['LeftLowerArm'][0]
        front, back = el+[0, 3, -2.5], el+[0, -3, -2.5]
        w = rig.weights('10 Antebrazos L', np.array([front, back]), self.bones)
        # Just past the joint, the inner (front) skin has already passed to the forearm.
        self.assertGreater(w['LeftLowerArm'][0], w['LeftLowerArm'][1])
        kn = self.bones['LeftLowerLeg'][0]
        w = rig.weights('07 Pierna L', np.array([kn+[0, -4, -2], kn+[0, 4, -2]]), self.bones)
        self.assertGreater(w['LeftLowerLeg'][0], w['LeftLowerLeg'][1])
        for values in (w,):
            np.testing.assert_allclose(sum(values.values()), 1, atol=1e-6)


class Ankles(unittest.TestCase):
    """Sock under long trousers, shoe collar and hem shared with the leg and the foot."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT/'tests'))
        from test_joints import character
        cls.bones, _, _ = character()

    def test_sock_only_with_long_trousers(self):
        self.assertIn(('08 Calcetines', 'Calcetín'), surfaces(bottom='jeans'))
        self.assertNotIn(('08 Calcetines', 'Calcetín'), surfaces(bottom='shorts'))

    def test_weights(self):
        ankle = self.bones['LeftFoot'][0]
        pts = np.array([ankle+[0, 0, -6], ankle+[0, 0, 8]])
        w = rig.weights('08 Calcetines', pts, self.bones)
        np.testing.assert_allclose(sum(w.values()), 1, atol=1e-6)
        self.assertGreater(w['LeftFoot'][0], .9)
        self.assertGreater(w['LeftLowerLeg'][1], .9)
        hem = np.array([ankle+[0, -5, 1], ankle+[0, 5, 1], ankle+[0, 0, 20]])
        w = rig.weights('07 Pierna L', hem, self.bones)
        np.testing.assert_allclose(sum(w.values()), 1, atol=1e-6)
        self.assertGreater(w['LeftFoot'][0], w['LeftFoot'][1])   # more at the back of the hem
        self.assertEqual(w['LeftFoot'][2], 0)
