"""Regression checks for the combined photo and portrait export, without private photos."""

from pathlib import Path
import os
import sys
import unittest
from unittest.mock import patch
import tempfile
from collections import Counter

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import create
import geometry
import groom
import mh_bake
import mh_finish
from unittest.mock import MagicMock

with patch.dict(sys.modules, bpy=MagicMock(), mathutils=MagicMock()):
    import rig
import npc_eyes


class Portrait(unittest.TestCase):
    def setUp(self):
        if not mh_finish.installed():
            # Exercise the same geometry and shading paths offline in a fresh checkout.
            def synthetic(name):
                y, x = np.indices((48, 48))
                a = (100 + (x + y) % 52).astype(np.float32)
                return (
                    np.repeat(a[:, :, None], 3, axis=2)
                    if name in ("female", "male")
                    else a
                )

            tiles = patch.object(mh_finish, "tile", synthetic)
            tiles.start()
            self.addCleanup(tiles.stop)
        self.r = dict(create.DEFAULT, **create.PRESETS["ana"])
        self.r.update(
            makehuman=True, smile=0.8, cut="waves", bottom="jeans", outer="none"
        )

    def test_shaded_portrait_with_and_without_photo(self):
        pts = np.array([[37, 1, -24], [32, 0, 0], [0, 75, 0]], float)
        old = np.full((3, 3), 0.5)
        photo = (
            Image.new("RGBA", (120, 150), (234, 138, 130, 255)),
            np.array([60, 60]),
            np.array([22, 0]),
            np.array([0, 22]),
            np.array([60, 86]),
            np.array([60, 105]),
            0.8,
        )
        with tempfile.TemporaryDirectory() as tmp:

            def paint(p):
                mh_finish.prepare(Path(tmp), self.r, p)
                with np.load(Path(tmp) / "portrait.npz") as pack:
                    return mh_bake.shade(pack, pts, old)

            a, b = paint(None), paint(photo)
            self.assertGreater(np.linalg.norm(a[0] - b[0]), 0.01)
            np.testing.assert_allclose(b[1:], old[1:])
            self.assertTrue(np.isfinite(b).all())

    def test_fibers_and_body_share_budget(self):
        with patch.dict(os.environ, SMS2_CLOSE_PREVIEW="1"):
            data = list(geometry.surfaces(self.r, 14000))
        cards = [(k, v, fs) for s, k, v, fs in data if k in groom.UV]
        self.assertGreater(len(groom.UV["Hebras"]), 500)
        self.assertLess(sum(sum(len(f) * 2 for f in fs) for _, _, fs in cards), 4000)
        for k, v, _ in cards:
            self.assertEqual(len(v), len(groom.UV[k]))
            self.assertTrue(np.isfinite(v).all())
        self.assertEqual(
            next(len(v) for s, k, v, _ in data if k == "Avellana"),
            len(npc_eyes.coordinates()),
        )

    def test_seat_is_welded_and_weights_match(self):
        with patch.dict(os.environ, SMS2_CLOSE_PREVIEW="1"):
            data = list(geometry.surfaces(self.r, 14000))
            v, f = next((v, f) for s, k, v, f in data if s == "07 Continuo")
        edges = Counter(
            tuple(sorted((a, b)))
            for batch in f
            for face in batch
            for a, b in zip(face, np.roll(face, 1))
        )
        self.assertEqual(max(edges.values()), 2)
        for (a, b), count in edges.items():
            if count == 1:
                self.assertTrue(
                    max(v[a, 2], v[b, 2]) < 12 or min(v[a, 2], v[b, 2]) > 100
                )
        bones = rig.skeleton(geometry.digits, self.r)
        w = rig.weights("07 Continuo", v, bones)
        np.testing.assert_allclose(sum(w.values()), 1)
        self.assertTrue(all(np.min(a) >= 0 for a in w.values()))

    def test_cap_and_textures(self):
        for t in np.linspace(0, np.pi, 8):
            self.assertGreater(mh_finish.crown(t, 0), 0.9)
            self.assertAlmostEqual(mh_finish.crown(t, 1), 0)
        for name in mh_finish.TILES:
            self.assertGreater(np.ptp(mh_finish.tile(name)), 5)

    def test_install_checks_inputs_before_build(self):
        import setup_makehuman

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(mh_finish, "ROOT", root):
                self.assertFalse(mh_finish.installed())
            with self.assertRaisesRegex(SystemExit, "Falta"):
                setup_makehuman.sources(root, False)
            (root / "base.obj").write_bytes(b"wrong version")
            with self.assertRaisesRegex(SystemExit, "incorrecto"):
                setup_makehuman.sources(root, False)

    def test_cap_fits_existing_accessory_limit(self):
        from atlas import sheet, fitted_visor

        lo, hi = np.array([-9, 170]), np.array([9, 182])
        cloud = np.array([[0, -8, 170], [0, 10, 182]])
        for medium in (False, True):
            cost = 0
            for back in (1, -1):
                for kind in ("crown", "visor"):
                    if kind == "crown":
                        verts, faces, _ = sheet(
                            kind, lo, hi, cloud, back, medium, self.r
                        )
                        if back == 1:
                            rim = np.asarray(verts[1:6])
                    else:
                        verts, faces, _ = fitted_visor(rim, back)
                        np.testing.assert_allclose(verts[::2], rim)
                        self.assertTrue(
                            np.all(np.asarray(verts[1::2])[:, 1] > rim[:, 1])
                        )
                    cost += 2 * len(faces)
            self.assertLessEqual(cost, 128)
