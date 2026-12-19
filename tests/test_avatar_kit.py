"""Kit de avatar: los controles son morfos exactos (misma malla), con el desplazamiento de los huesos."""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import avatar_kit
import create
from controls import CONTROLS


class AvatarKit(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.recipe = {**create.DEFAULT, 'vest': True}
        cls.kit = avatar_kit.compute(cls.recipe, 10000, keys=['build', 'shoulders', 'nose', 'hips', 'lid_rest'])

    def test_controls(self):
        keys = avatar_kit.controls()
        for k in avatar_kit.APART:
            self.assertNotIn(k, keys)
        self.assertTrue(all(CONTROLS[k].affects_mesh for k in keys))
        self.assertGreater(len(keys), 100)

    def test_morphs(self):
        self.assertEqual(set(self.kit['morphs']), {n for k in ('build', 'shoulders', 'nose', 'hips') for n in (k+'.max', k+'.min')})
        self.assertNotIn('lid_rest', self.kit['controls'])         # sin rig facial no mueve nada
        # el chaleco sigue al cuerpo
        self.assertIn('06 Chaleco|Alta visibilidad', self.kit['morphs']['build.max'])
        self.assertNotIn('01 Rostro|Piel', self.kit['morphs']['hips.max'])
        self.assertIn('01 Rostro|Piel', self.kit['morphs']['nose.max'])

    def test_morph_reproduces_the_recipe(self):
        import geometry
        c = CONTROLS['build']
        base = {**self.recipe, **self.kit['base']}
        half = (c.default+c.high)/2
        want = {s+'|'+k: v for s, k, v, _ in geometry.surfaces({**base, 'build': c.high}, 10000)}
        rest = {s+'|'+k: v for s, k, v, _ in geometry.surfaces(base, 10000)}
        for p, (idx, d) in self.kit['morphs']['build.max'].items():
            got = rest[p].copy()
            got[idx] += d
            np.testing.assert_allclose(got, want[p], atol=1e-4, err_msg=p)
        self.assertGreater(half, c.default)

    def test_preset_and_endpoint(self):
        recipe = {**create.DEFAULT, **create.PRESETS['ana'], 'build': CONTROLS['build'].low}
        kit = avatar_kit.compute(recipe, 8000, keys=['build', 'nose'])
        self.assertEqual(kit['controls']['nose']['base'], recipe['nose'])
        self.assertEqual(kit['controls']['build']['morphs'], ['build.max'])
        rest, bones = avatar_kit._build(recipe, 8000)
        end, target = avatar_kit._build({**recipe, 'build': CONTROLS['build'].high}, 8000)
        for p, (idx, delta) in kit['morphs']['build.max'].items():
            np.testing.assert_allclose(rest[p][idx] + delta, end[p][idx], atol=1e-4)
        for name, delta in kit['bones']['build.max'].items():
            np.testing.assert_allclose(np.array(bones[name]) + delta, target[name], atol=1e-6)

    def test_bones(self):
        moved = self.kit['bones']['shoulders.max']
        for side in ('Left', 'Right'):
            head = moved[side+'UpperArm'][0]
            self.assertGreater(abs(head[0]), .3)                  # el hombro se abre hacia afuera
        self.assertEqual(self.kit['bones']['nose.max'], {})

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'kit.npz'
            avatar_kit.save(self.kit, path)
            back = avatar_kit.load(path)
        self.assertEqual(back['controls'], self.kit['controls'])
        for name, parts in self.kit['morphs'].items():
            for p, (idx, d) in parts.items():
                np.testing.assert_array_equal(back['morphs'][name][p][0], idx)
                np.testing.assert_array_equal(back['morphs'][name][p][1], d)

    def test_game_axes(self):
        # generador (X, Y, Z arriba, escala s, Y reflejada) -> NPC girado 180 grados -> glTF (Y arriba)
        self.assertEqual(avatar_kit.to_game([1, 2, 3], .5), [-.5, 1.5, -1.0])


if __name__ == '__main__':
    unittest.main()
