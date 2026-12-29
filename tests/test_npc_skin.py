import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import npc_skin


class Skin(unittest.TestCase):
    def test_recipe_seed_and_fade(self):
        points = np.array([[1.3, 0., -.9], [0., 3., 0.], [0., 0., -4.]])
        fields = npc_skin.skin_fields(points, 2**32-1)
        for actual, repeated in zip(fields, npc_skin.skin_fields(points, 2**32-1)):
            np.testing.assert_array_equal(actual, repeated)
        np.testing.assert_array_equal(fields[0], [1, 0, 0])
        self.assertFalse(np.allclose(fields[1][0], npc_skin.skin_fields(points, 1)[1][0]))

    def test_cheek_is_more_matte_than_nose(self):
        patch = np.random.default_rng(7).normal(0, .12, (500, 3))
        points = np.vstack((patch+[1.3, 0, -.9], patch+[0, 0, -.62]))
        rough = npc_skin.skin_fields(points, 7)[2]
        self.assertGreater(rough[:500].mean(), rough[500:].mean()+.1)

    def test_island_coverage_and_normal_length(self):
        xyz = np.array([[-1., 0., -1.], [1., 0., -1.], [1., 0., 1.], [-1., 0., 1.]])
        uv = (xyz[:, [0, 2]]+1)/4
        triangles = np.array([[0, 1, 2], [2, 3, 0], [1, 1, 1]])
        eyes = np.array([[-1., 0., 0.], [1., 0., 0.]])
        colour = np.ones((1024, 4))
        normal = np.tile([.5, .5, 1., 1.], (1024, 1))
        rough = np.ones(1024)
        npc_skin.finish(32, xyz, uv, triangles, eyes, colour, normal, rough, [.9, .5, .3], 2)
        inside = np.zeros((32, 32), bool)
        inside[:16, :16] = True
        np.testing.assert_array_equal((rough < 1).reshape(32, 32), inside)
        np.testing.assert_array_equal(colour[~inside.ravel()], 1)
        # Linear .3 is near .584 in the byte atlas, before mixing in the original.
        self.assertGreater(colour[inside.ravel(), 2].mean(), .60)
        np.testing.assert_array_equal(normal[~inside.ravel(), :2], .5)
        self.assertTrue(np.all((colour >= 0) & (colour <= 1)))
        np.testing.assert_allclose(np.linalg.norm(normal[:, :3]*2-1, axis=1), 1)

    def test_filter_margin_does_not_wrap_or_overwrite_another_island(self):
        atlas = np.zeros(64)
        atlas[0], atlas[5] = .5, .8
        npc_skin.extend(8, np.array([0, 5]), atlas)
        np.testing.assert_array_equal(atlas.reshape(8, 8)[:3, :3], .5)
        self.assertEqual(atlas[5], .8)
        self.assertEqual(atlas[-1], 0)
        self.assertEqual(atlas[3*8], 0)
