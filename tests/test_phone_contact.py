import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from phone_contact import planes, seat


class ContactTests(unittest.TestCase):
    def test_volume(self):
        # A through-cut without inside vertices, a contained triangle, and
        # a diagonal near miss that overlaps on all three box face axes.
        faces = np.array(
            [
                [[-2.0, 0, 0], [2, 0, 0], [0, 2, 0]],
                [[0, 0, 0], [0.1, 0, 0], [0, 0.1, 0]],
                [[0.9, 1.4, 0], [1.4, 0.9, 0], [1.4, 1.4, 0]],
            ]
        )
        gaps = planes(faces, np.ones(3))[1].max(axis=1)
        np.testing.assert_array_equal(gaps < 0, [True, True, False])

    def test_corner(self):
        rear = np.array([[0, 1.1, 0], [0.3, 1.1, 0], [0, 1.1, 0.4]])
        faces = np.stack([rear, rear[:, [1, 0, 2]]])
        delta = seat(faces, np.ones(3))
        np.testing.assert_allclose(delta, [0.07, 0.07, 0], atol=1e-6)

    def test_subpixel_island(self):
        from hand_atlas import hand_texels

        # Even when a sliver misses every pixel centre, bilinear sampling
        # must see its own material on both sides of the UV boundary.
        triangles = np.array([[[3.99, 4.01], [4.02, 4.02], [4.01, 4.04]]]) / 8
        actual = hand_texels(8, triangles).reshape(8, 8)
        expected = np.zeros((8, 8), bool)
        expected[3:5, 3:5] = True
        np.testing.assert_array_equal(actual, expected)


class DetachableTests(unittest.TestCase):
    def test_limited_reseat(self):
        from phone_contact import reseat

        half = np.array([36., 4.8, 75.])
        finger = np.array([[[0., 4.4, 0.], [2., 4.4, 0.], [0., 4.4, 2.]]])
        shift = reseat(finger, half)
        np.testing.assert_allclose(shift, [0., -.65, 0.])
        np.testing.assert_array_equal(reseat(finger - shift, half), np.zeros(3))
        with self.assertRaises(ValueError):
            reseat(np.concatenate([finger, -finger]), half)
        with self.assertRaises(ValueError):
            reseat(finger - [0., 1., 0.], half)


class CaptureTests(unittest.TestCase):
    def test_lod_reference(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from sms2_phone import share_capture

        def fixture():
            return SimpleNamespace(
                names=['upperarm_l', 'lowerarm_l', 'hand_l'],
                inverse=np.repeat(np.eye(4)[None], 3, axis=0),
                doc={'animations': [{'name': 'celular-loop'}, {'name': 'reposo'}]},
                tracks=Mock(return_value=(np.arange(3), np.eye(3))),
                replace=Mock(),
            )

        model, other = fixture(), fixture()
        share_capture(model, other)
        model.replace.assert_called_once()
        self.assertEqual(model.replace.call_args.args[0]['name'], 'celular-loop')
        other.tracks.return_value = (np.arange(4), np.eye(3))
        with self.assertRaisesRegex(ValueError, 'Duración'):
            share_capture(model, other)
        other.inverse[0, 1, 3] = .1
        with self.assertRaisesRegex(ValueError, 'esqueleto'):
            share_capture(model, other)
