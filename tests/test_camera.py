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
        cls.body = np.concatenate([v for (s, k), v in cls.worn.items() if s == 'ACC/camera/Camera/body'])

    def test_only_the_camera_is_added(self):
        added = {s for s, k in set(self.worn)-set(self.base)}
        self.assertEqual(added, {'ACC/camera/Camera/body', 'ACC/camera/UpperChest/neck1', 'ACC/camera/UpperChest/neck-1'})
        for key in self.base:
            np.testing.assert_array_equal(self.base[key], self.worn[key], str(key))

    def test_dslr_size(self):
        size = np.ptp(self.body, axis=0)
        self.assertAlmostEqual(size[0], 13.5, delta=1.0)          # ancho con los ojales
        self.assertGreater(size[1], 12.0)                         # cuerpo y objetivo 18-55
        lens = self.worn[('ACC/camera/Camera/body', 'Lente')]
        self.assertAlmostEqual(np.ptp(lens[lens[:, 1] > lens[:, 1].mean()][:, 0]), 5.2, delta=.6)

    def test_grip_on_the_right(self):
        grip = self.worn[('ACC/camera/Camera/body', 'Goma texturada')]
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

    def test_bone_and_weights(self):
        from skeleton import skeleton
        recipe = {**create.DEFAULT, 'camera': True}
        list(geometry.surfaces(recipe, 100000))
        bones = skeleton(list(geometry.digits), recipe, None, dict(geometry.CAMERA))
        head, tail, parent = bones['Camera']
        self.assertEqual(parent, 'UpperChest')
        self.assertLess(np.linalg.norm(head-self.body.mean(0)), 4)          # en el centro de la cámara
        self.assertGreater((tail-head)[1], 5)                               # hacia el objetivo
        self.assertNotIn('Camera', skeleton(list(geometry.digits), create.DEFAULT))
        w = rig.weights('ACC/camera/Camera/body', self.body, bones)
        self.assertEqual(set(w), {'Camera'})
        strap = self.worn[('ACC/camera/UpperChest/neck1', 'Correa')]
        w = rig.weights('ACC/camera/UpperChest/neck1', strap, bones)
        np.testing.assert_allclose(w['Camera']+w['UpperChest'], 1)
        self.assertGreater(w['Camera'][np.argmin(strap[:, 2])], .99)        # en el ojal, con la cámara
        self.assertEqual(w['Camera'][np.argmax(strap[:, 2])], 0)           # detrás del cuello, con el pecho


class Shooting(unittest.TestCase):
    """Tomar_foto sin Blender: cámara en el ojo, brazos que alcanzan y bucle cerrado."""

    @classmethod
    def setUpClass(cls):
        import camera_motion as cm
        from skeleton import skeleton
        import face as fc
        cls.cm = cm
        recipe = {**create.DEFAULT, 'camera': True}
        parts = {}
        for s, k, v, f in geometry.surfaces(recipe, 100000):
            parts.setdefault((s, k), []).append(v)
        cls.bones = skeleton(list(geometry.digits), recipe, None, dict(geometry.CAMERA))
        cls.rest = (np.array(geometry.CAMERA['origin']), np.array(geometry.CAMERA['tilt']))
        eyes = np.concatenate([np.concatenate(v) for (s, k), v in parts.items() if s == '01 Rostro' and k in fc.EYEBALL])
        right = eyes[eyes[:, 0] < 0]
        cls.eye = np.array([right[:, 0].mean(), right[:, 1].max(), right[:, 2].mean()])
        cls.target = cm.aim(cls.bones, cls.eye)

    def test_eyepiece_at_the_right_eye(self):
        p, q, up = self.cm.camera_at(self.rest, self.target, 45)
        self.assertEqual(up, 1)
        eyepiece = p+q@self.cm.EYEPIECE
        np.testing.assert_allclose(eyepiece, self.eye+[0, self.cm.RELIEF, 0], atol=.3)        # con el leve balanceo al encuadrar
        np.testing.assert_allclose(q, np.eye(3), atol=1e-9)                   # nivelada

    def test_every_frame_is_reachable_and_the_loop_closes(self):
        for one_hand in (False, True):
            first = None
            for f in range(1, self.cm.END+1):
                out, hold = self.cm.pose(self.bones, self.rest, self.target, 1 if f == self.cm.END else f, one_hand)
                if first is None:
                    first = out
            for k, v in first.items():
                np.testing.assert_allclose(v[0], out[k][0], atol=1e-9, err_msg=k)
            self.assertEqual('LeftHand' in out, not one_hand)

    def test_nothing_in_front_of_the_lens(self):
        """Ningún punto de las manos (muñeca, palma y dedos extendidos, sin la flexión que los acerca a la palma)
        delante del objetivo mientras dispara."""
        cm = self.cm
        names = [n for n in self.bones if n.startswith(('Left', 'Right')) and any(k in n for k in ('Hand', 'Index', 'Middle', 'Ring', 'Little', 'Thumb'))]
        for f in (45, 54, 70):
            out, _ = cm.pose(self.bones, self.rest, self.target, f, False)
            p, q, _ = cm.camera_at(self.rest, self.target, f)
            for side in ('Left', 'Right'):
                # rotación global de la mano: brazo, antebrazo y mano compuestos
                R = out[side+'UpperArm'][0]@out[side+'LowerArm'][0]@out[side+'Hand'][0]
                wrist = self._wrist(out, side)
                for n in names:
                    if not n.startswith(side):
                        continue
                    for pt in self.bones[n][:2]:
                        local = q.T@(wrist+R@(pt-self.bones[side+'Hand'][0])-p)
                        radial = np.hypot(*(local-cm.LENS_AXIS)[[0, 2]])
                        self.assertFalse(local[1] > cm.LENS_FRONT-.5 and radial < 3.6, (f, n, local.round(1)))

    def _wrist(self, out, side):
        b = self.bones
        R1 = out[side+'UpperArm'][0]
        R2 = R1@out[side+'LowerArm'][0]
        sh, el, wr = (b[side+k][0] for k in ('UpperArm', 'LowerArm', 'Hand'))
        return sh+R1@(el-sh)+R2@(wr-el)

    def test_rests_on_the_chest_between_shots(self):
        for f in (1, 140):
            p, q, up = self.cm.camera_at(self.rest, self.target, f)
            np.testing.assert_allclose(p, self.rest[0], atol=1e-6)


if __name__ == '__main__':
    unittest.main()
