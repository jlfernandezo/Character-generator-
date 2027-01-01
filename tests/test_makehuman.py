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
            profiles = patch("mh_cloth.profile", return_value=np.zeros((25,48)))
            profiles.start()
            self.addCleanup(profiles.stop)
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

    def test_low_pinna_closed_and_wound(self):
        for level, cost in ((8000, 192), (14000, 272)):
            with patch.dict(os.environ, SMS2_CLOSE_PREVIEW="1"):
                v, faces = next((v, f) for s, k, v, f in geometry.surfaces(self.r, level)
                                if s == "01 Rostro" and k == "Pómulo")
            edges = Counter()
            triangles = 0
            for batch in faces:
                for face in batch:
                    edges.update(zip(face, np.roll(face, 1)))
                    triangles += len(face)-2
            self.assertEqual(triangles, cost)
            self.assertTrue(all(n == 1 and edges[b,a] == 1 for (a,b), n in edges.items()))
            for ear in np.split(v, 2):
                self.assertGreater(np.ptp(ear[:, 2]), 4.)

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

    def test_cap_closed_bill_and_budget(self):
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
                            np.testing.assert_allclose(rim[:,2], rim[::-1,2])
                    else:
                        verts, faces, _ = fitted_visor(rim, back)
                        points = np.asarray(verts)
                        np.testing.assert_allclose(points[:18:4], rim)
                        if back == 1:
                            upper = points[1::2]
                            top_faces = faces
                        else:
                            np.testing.assert_allclose(points[18:], upper)
                            self.assertEqual(faces[:16], [f[::-1] for f in top_faces])
                            self.assertTrue(np.all(upper[:,2] > points[1:18:2,2]))
                        tip = points[1:18:2]
                        self.assertGreater(tip[4,1]-rim[2,1], 5.5)
                        self.assertLess(tip[4,2], rim[2,2])
                        self.assertTrue(np.all(np.diff(tip[:,0]) > 0))
                        self.assertTrue(
                            np.all(tip[:,1] > points[:18:2,1])
                        )
                    cost += sum(len(f)-2 for f in faces)
            # The closed edge shares the existing 128 triangle cap allowance.
            self.assertEqual(cost, 122)

    def test_fabrics_and_shape_transfer(self):
        import mh_cloth
        for material, bottom, top, expected in [
            ("Algodón","jeans","tee","jersey"),
            ("Chino","jeans","tee","denim"),
            ("Chino","cargo","tee","cargo"),
            ("Alta visibilidad","cargo","tee","mesh"),
            ("Sarga verde petróleo","jeans","turtleneck","wool"),
            ("Bufanda","jeans","turtleneck","knit"),
        ]:
            self.assertEqual(mh_bake.textile(material,bottom,top)[0], expected)
        # Slice a small non-circular prism without depending on the downloads.
        obj = "".join(f"v {x} {y} {z}\n" for y in (0,2) for x,z in
                      [(0,1),(1,1),(1,-1),(-1,-1),(-1,1)])
        obj += "".join(f"f {i+1} {(i+1)%5+1} {(i+1)%5+6} {i+6}\n" for i in range(5))
        shape = mh_cloth.sections(obj.encode(),.1,1.9)
        self.assertGreater(np.ptp(shape),.02)
        with patch("mh_cloth.profile", return_value=shape):
            offsets = mh_cloth.drape("cargo", np.array([0,2*np.pi]), 70, 10, 76)
            np.testing.assert_allclose(*offsets)

    def test_smile_keeps_cheeks_ordered(self):
        # Sample a horizontal strip through the corners at different heights.
        x, h = np.meshgrid(np.linspace(-6, 6, 121), np.linspace(-8, -3, 17))
        p = np.column_stack((x.ravel() - 1, np.full(x.size, 11.0), h.ravel() + 167))
        q = mh_finish.sculpt(p.copy(), 1.0)
        width = np.diff(q[:, 0].reshape(x.shape), axis=1)
        self.assertGreater(width.min(), 0.065)
        self.assertLess(width.max(), 0.13)
        # A smile must not lift the nasal tip.
        tip = np.array([[-1.0, 14.0, 163.5]])
        np.testing.assert_allclose(
            mh_finish.sculpt(tip.copy(), 0), mh_finish.sculpt(tip.copy(), 1), atol=0.02
        )

    def test_nasal_profile(self):
        z = np.linspace(0, -5, 101)
        y = mh_finish.facial_surface(np.zeros_like(z), z, np.full_like(z, 13.0))
        # No local dip between the bridge and tip. A rounded apex, not a spike.
        self.assertTrue((np.diff(y[:71]) >= -1e-4).all())
        self.assertLess(abs(np.diff(y[55:79], n=2)).max(), 0.035)
        self.assertTrue(-3.85 < z[np.argmax(y)] < -3.2)
        self.assertGreater(y.max() - y[0], 1.25)

    def test_nostril_normals_face_outwards(self):
        with patch.dict(os.environ, SMS2_CLOSE_PREVIEW="1"):
            vs, fs = next(
                (v, f)
                for s, k, v, f in geometry.surfaces(self.r, 14000)
                if s == "01 Rostro" and k == "Comisuras"
            )
        for patch_faces in fs[:2]:
            a, b, c = vs[patch_faces[:, :3]].transpose(1, 0, 2)
            self.assertGreater(np.cross(b - a, c - a)[:, 1].mean(), 0)

    def test_relax_flat_cheek_triangle_only(self):
        import portrait

        # Synthetic fan in the XZ plane. The middle vertex has slipped below its base.
        ring = np.array(
            [
                [33, -75, 1500],
                [43, -75, 1500],
                [41, -75, 1504],
                [35, -75, 1504],
                [38, -75, 1499.9],
            ]
        )
        tris = np.array([[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
        fixed = portrait.relax_cheeks(ring, tris, 1700)
        np.testing.assert_allclose(fixed[:4], ring[:4])
        self.assertGreater(fixed[4, 2], 1500)
        away = ring + [0, 0, -120]
        np.testing.assert_array_equal(portrait.relax_cheeks(away, tris, 1700), away)

    def test_mouth_shadows_are_not_projected_on_cheeks(self):
        # A broad shadow on either side of a smile is lighting, not pigment.
        pts = np.array([[-38, 0, -62], [38, 0, -62], [0, 0, 30]], float)
        old = np.full((3, 3), 0.55)

        def paint(value):
            photo = (
                Image.new("RGBA", (160, 180), (value, value, value, 255)),
                np.array([80, 55]),
                np.array([40, 0]),
                np.array([0, 40]),
                np.array([80, 102]),
                np.array([80, 130]),
                0.8,
            )
            with tempfile.TemporaryDirectory() as tmp:
                mh_finish.prepare(Path(tmp), self.r, photo)
                with np.load(Path(tmp) / "portrait.npz") as pack:
                    return mh_bake.shade(pack, pts, old)

        light, dark = paint(216), paint(135)
        np.testing.assert_allclose(light[:2], dark[:2], atol=1e-5)

    def test_skin_detail_retains_grain_without_mask_edges(self):
        rgba = np.full((100, 120, 4), 190, np.uint8)
        rgba[:, :, 3] = 255
        rgba[:, :40] = 0
        rgba[50, 70, :3] = 202
        detail = mh_finish.skin_detail(Image.fromarray(rgba), np.array([48, 0]))
        self.assertGreater(detail[50, 70, 0], 6)
        self.assertEqual(np.max(abs(detail[:, :50])), 0)

    def test_closed_lip_grid_is_shared_after_morphs(self):
        import mh_mouth

        for sex, smile in [("female", 1.0), ("male", 0.0)]:
            recipe = dict(
                self.r,
                sex=sex,
                smile=smile,
                upper_lip=1.07,
                lower_lip=0.93,
                corner_height=1.04,
            )
            with patch.dict(os.environ, SMS2_CLOSE_PREVIEW="1"):
                lips = {
                    k: v.reshape(len(mh_mouth.ROWS), mh_mouth.COLUMNS, 3)
                    for s, k, v, _ in geometry.surfaces(recipe, 14000)
                    if s == "01 Rostro" and k in ("Labio", "Bermellón")
                }
            top, low = lips["Labio"], lips["Bermellón"]
            np.testing.assert_allclose(top[0], low[0], atol=1.0e-7)
            self.assertTrue((top[-1, :, 2] > low[-1, :, 2]).all())
            self.assertGreater(np.diff(top[0, :, 0]).min(), 0.0)

    def test_lip_contact_is_soft_and_tinted(self):
        import mh_mouth

        f = np.array([0.0, 0.25, 0.5, 1.0])
        skin = np.array([0.63, 0.45, 0.37])
        for upper in [True, False]:
            color = mh_mouth.pigment(np.zeros_like(f), f, skin, upper)
            self.assertTrue(np.all(color[0] < color[1]))
            self.assertLess(
                np.linalg.norm(color[-1] - skin), np.linalg.norm(color[2] - skin)
            )
            self.assertTrue(np.all((color >= 0) & (color <= 1)))

    def test_small_atlas_lips_are_separate_from_eye_tiles(self):
        import mh_mouth

        for size in (512, 1024):
            strip, width, _, _ = npc_eyes.layout(size)
            top, bottom = [
                mh_mouth.compact_uv(size, strip, upper) * size
                for upper in (True, False)
            ]
            self.assertGreaterEqual(top[:, 0].min(), width * 2 + 4)
            self.assertGreaterEqual(bottom[:, 0].min() - top[:, 0].max(), 8)
            self.assertLessEqual(bottom[:, 0].max(), size - 4)
            for patch_uv in (top, bottom):
                self.assertGreaterEqual(patch_uv[:, 1].min(), size - strip + 4)
                self.assertLessEqual(patch_uv[:, 1].max(), size - 4)

    def test_subpixel_skin_island_gets_colour_without_overwriting_samples(self):
        uv = (
            np.array(
                [
                    [2.01, 1.01],
                    [2.28, 1.01],
                    [2.01, 1.28],
                    [6.1, 3.1],
                    [6.9, 3.1],
                    [6.8, 3.9],
                ]
            )
            / 8
        )
        xyz = np.column_stack((uv, np.ones(len(uv))))
        tris = np.arange(6).reshape(2, 3)
        ids, p = mh_bake.missing_skin_samples(8, xyz, uv, tris, [3 * 8 + 6])
        np.testing.assert_array_equal(ids, [1 * 8 + 2])
        np.testing.assert_allclose(p[0], xyz[:3].mean(axis=0))
