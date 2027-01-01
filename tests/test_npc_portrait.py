"""Motion, clearance and age controls, no private portraits or Blender required."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import create
import mh_bake
import npc_eyes


class NPCPortrait(unittest.TestCase):
    def setUp(self):
        self.recipe = dict(create.DEFAULT, makehuman=True)

    def test_expression_limits(self):
        for smile in (0., 1.):
            for side in (-1, 1):
                heights = []
                for rest in (0., .20, .36):
                    _, z = npc_eyes.opening(side, dict(self.recipe, smile=smile, lid_rest=rest))
                    self.assertGreater(np.diff(z, axis=0).min(), 0)
                    heights.append(np.ptp(z[:, 9]))
                self.assertTrue(np.all(np.diff(heights)<0))

    def test_cornea_and_motions(self):
        panels = []
        for side in (-1, 1):
            x, z = npc_eyes.opening(side, self.recipe)
            panels.append(np.stack((x, 0*x, z), axis=-1))
        p = np.array(panels).reshape(-1, 3)*.01
        p[:, 1] -= 1.8*npc_eyes.cornea()
        poses = dict(npc_eyes.poses(p))
        shape = (2, 5, 19, 3)
        closed = poses["blink"].reshape(shape)
        np.testing.assert_allclose(closed[:,0], closed[:,-1])
        self.assertTrue((closed[...,1]>0).all())
        for name, sign in (("lookLeft", -1), ("lookRight", 1)):
            q = poses[name].reshape(shape)
            np.testing.assert_allclose(q[:,[0,-1]], p.reshape(shape)[:,[0,-1]], atol=1.e-10)
            self.assertTrue((q[...,1]<0).all())
            self.assertTrue((sign*(q[:,2,9,0]-p.reshape(shape)[:,2,9,0])>.002).all())
            # A converging quad or reversed face would fold the iris.
            self.assertTrue((np.diff(q[...,0], axis=2)*np.array([-1,1])[:,None,None]>0).all())
        uv = np.array([[.86,.74], [.86,.68]])
        moved = npc_eyes.closed_lashes(p[:2], uv, p)
        self.assertLess(moved[0,2], p[0,2])
        np.testing.assert_array_equal(moved[1], p[1])

    def test_age_only_on_face(self):
        p = np.array([[0,0,31], [0,80,31], [0,0,-62], [31,0,0]],float)
        np.testing.assert_array_equal(mh_bake.expression_lines(p, 0), 0.)
        age = mh_bake.expression_lines(p, 1.)
        self.assertGreater(age[0], .2)
        np.testing.assert_allclose(age[1:], 0., atol=.001)
