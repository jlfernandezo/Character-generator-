"""Synthetic correspondences only. No detector weights or photos needed."""
import sys
import unittest
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from create import DEFAULT
from face_scan import reconstruct, apply_scan, MID
from multiview import profile


def cloud():
    xyz = np.random.default_rng(7).normal(size=(478, 3))*[50, 75, 17]
    xyz[[33, 133, 362, 263]] = [[x, 0, 0] for x in (-70, -30, 30, 70)]
    xyz[MID] = [[0, 0, 0], [0, 30, -14], [0, 55, -32],
                [0, 90, -15], [0, 140, -8]]
    xyz[14] = xyz[13]
    return xyz + [300, 400, 0]


def turn(xyz, angle):
    return xyz @ Rotation.from_euler('y', angle, degrees=True).as_matrix()*1.4 + [180, 30, 60]


class Scan(unittest.TestCase):
    def test_pose_scale_order_and_duplicate_front(self):
        p = cloud()
        views = [turn(p, a) for a in (-42, -22, 29, 50)]
        for others in [views, list(reversed(views))]:
            xy, scan = reconstruct(p, [p, *others])
            self.assertEqual(scan['skipped'], 1)
            self.assertEqual(sorted(scan['yaws']), [-42, -22, 0, 29, 50])
            np.testing.assert_allclose(scan['depths'], [.14, .32, .15, .08], atol=1e-9)
            np.testing.assert_allclose(xy, p[:, :2], atol=1e-9)

    def test_correct_depth_despite_outlier(self):
        p = cloud()
        views = [turn(p, a) for a in (-40, -25, 30, 40)]
        p[199, 2] += 10
        views[1][199, 0] += 100
        _, scan = reconstruct(p, views)
        self.assertAlmostEqual(scan['depths'][-1], .08, delta=.025)

    def test_insufficient_or_invalid_views(self):
        p = cloud()
        bad = turn(p, 30)
        bad[14, 1] += 100
        for others in ([], [p], [turn(p, 12)], [p]*12, [bad], [p[:100]], [p*np.nan]):
            with self.assertRaises(ValueError):
                reconstruct(p, others)

    def test_locks_blink_and_no_private_data_in_report(self):
        def pair(n):
            return [[130, 110], [130+n, 110]]
        keys = ('eye_left', 'eye_right', 'lid_left', 'lid_right',
                'nose_wings', 'lip_corners', 'lip_gap')
        fit = dict(eyes=[[110, 100], [210, 100]], nose=[160, 175], mouth=[160, 208],
                   features=dict(zip(keys, map(pair, [42, 43, 0, 0, 63, 82, 1]))))
        scan = dict(fit=fit, yaws=[0, 33], skipped=0,
                    depths=profile(dict(DEFAULT, tip_depth=1.06)).tolist())
        c, report = apply_scan(DEFAULT, dict(scan=scan, image='private.jpg'), {'tip_depth'})
        self.assertTrue(report['blink_guard'])
        self.assertEqual(report['depth']['views'], 2)
        for key in ('lid_rest', 'tip_depth', 'face_rig'):
            self.assertEqual(c[key], DEFAULT[key])
        for key in ('private.jpg', 'features', 'yaws', 'depths'):
            self.assertNotIn(key, str(report))
        with self.assertRaises(ValueError):
            apply_scan(DEFAULT, dict(scan=dict(scan, depths=[1]*3)))

    def test_cli_reference_keeps_frontal_pixels_and_hides_extra_paths(self):
        import json
        import tempfile
        from unittest.mock import patch
        from PIL import Image
        import detect_face
        p = cloud()
        p[[468, 473, 2], :2] = [[250, 400], [350, 400], [300, 465]]
        second = turn(p, 32)
        second[2, 1] += 5
        with tempfile.TemporaryDirectory() as tmp:
            a, b, out = [Path(tmp)/name for name in ('front.png', 'other.png', 'scan.json')]
            for path in (a, b):
                Image.new('RGB', (1000, 1000)).save(path)
            argv = ['detect_face.py', str(a), '--more', str(b), '--out', str(out)]
            with patch.object(sys, 'argv', argv), patch.object(detect_face, 'detect', side_effect=[p, second]):
                detect_face.main()
            data = json.loads(out.read_text())
            self.assertEqual(data['nose'], [300, 465])
            self.assertNotEqual(data['nose'], data['scan']['fit']['nose'])
            self.assertNotIn('other.png', out.read_text())
            self.assertEqual(data['scan']['yaws'], [0, 32])
