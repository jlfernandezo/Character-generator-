"""Motion, clearance and age controls, no private portraits or Blender required."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import create
import faces
import mh_bake
import npc_eyes


class NPCPortrait(unittest.TestCase):
    def setUp(self):
        self.recipe = dict(create.DEFAULT, makehuman=True)

    def test_round_makehuman_lids(self):
        points = np.array([[2.1, 12., 167.5], [2.1, 12., 166.5]])
        recipe = dict(self.recipe, face_shape="round")
        opening = np.ptp(faces.sculpt(points, recipe)[:, 2])
        original = np.ptp(faces.sculpt(points, dict(recipe, makehuman=False))[:, 2])
        self.assertTrue(1. < opening < 1.06)
        self.assertGreater(original, opening + .10)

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

    def test_subpixel_island_gets_matching_pbr_across_uv_cut(self):
        uv = np.array([[.10,.10],[.11,.10],[.10,.11]])
        xyz = np.array([[.4,0,0], [.44,0,0], [.4,0,.1]])
        eyes = np.array([[-.5,0,0],[.5,0,0]])
        covered = np.array([2,15])
        positions = np.array([[-.5,0,0],[.41,0,0]])
        roughness = np.arange(16, dtype=float)
        normal = np.arange(16*3, dtype=float).reshape(16,3)
        ids = mh_bake.complete_face(4, xyz, uv, np.array([[0,1,2]]), covered,
                                    positions, eyes, roughness, normal)
        np.testing.assert_array_equal(ids, [2,15,0])
        np.testing.assert_array_equal(normal[0], normal[15])
        self.assertEqual(roughness[0], 15.)
        np.testing.assert_array_equal(roughness[1:], np.arange(1,16))

    def test_jaw_sliver_between_texel_rows(self):
        # A triangle 7.4 pixels long and just over half a pixel high.
        uv = np.array([[8.83, 5.34], [10.07, 4.81], [2.66, 4.81]]) / 16
        xyz = np.array([[1.2,1.3,-1.3], [1.2,1.4,-1.3], [1.1,1.4,-1.3]])
        eyes = np.array([[-.5,0,0],[.5,0,0]])
        layer = np.zeros(256)
        layer[32] = .75
        layer[74] = .31
        ids = mh_bake.complete_face(16, xyz, uv, np.array([[0,1,2]]),
                                    np.array([32,74]), xyz[:2], eyes, layer)
        self.assertTrue(set(range(67,74)).issubset(ids))
        self.assertTrue((layer[67:74] > 0).all())
        self.assertEqual(layer[74], .31)
        self.assertEqual(layer[65], 0.)

    def test_grey_tufts_preserve_card_coverage(self):
        import tempfile
        from unittest.mock import patch
        from PIL import Image
        import mh_finish
        tiles = {"beard": (0.,0.,.08,.05), "moustache": (.08,0.,.12,.05)}
        with tempfile.TemporaryDirectory() as folder, patch.object(
                mh_finish, "tile", return_value=np.full((32,32),120.)):
            def sample(gray):
                path = Path(folder) / "fibres.png"
                mh_finish.fibers(dict(self.recipe, hair_gray=gray), tiles, path)
                with Image.open(path) as im:
                    return np.asarray(im.crop((0,0,246,102)))
            dark, grey = sample(0.), sample(.65)
            np.testing.assert_array_equal(dark[:,:,3],grey[:,:,3])
            np.testing.assert_array_equal(grey,sample(.65))
            self.assertGreater(grey[:,:,:3].mean(),dark[:,:,:3].mean())

    def test_root_colour_tracks_complexion_without_changing_coverage(self):
        import tempfile
        from unittest.mock import patch
        from PIL import Image
        import mh_finish
        with tempfile.TemporaryDirectory() as folder, patch.object(
                mh_finish, "tile", return_value=np.full((32,32),120.)):
            def paint(skin):
                path = Path(folder) / "edge.png"
                mh_finish.fibers(dict(self.recipe, skin=skin), {"edge": (0.,0.,.1,.1)}, path)
                with Image.open(path) as im:
                    return np.asarray(im.crop((0,0,205,205)))
            a, b = paint("895438"), paint("d69b74")
            np.testing.assert_array_equal(a[:,:,3], b[:,:,3])
            np.testing.assert_array_equal(a[90:], b[90:])
            visible = a[:32,:,3] >= 128
            self.assertGreater(visible.sum(), 100)
            self.assertGreater(b[:32,:,:3][visible].mean(), a[:32,:,:3][visible].mean()+5)

    def test_age_only_on_face(self):
        p = np.array([[0,0,31], [0,80,31], [0,0,-62], [31,0,0]],float)
        np.testing.assert_array_equal(mh_bake.expression_lines(p, 0), 0.)
        age = mh_bake.expression_lines(p, 1.)
        self.assertGreater(age[0], .2)
        np.testing.assert_allclose(age[1:], 0., atol=.001)
