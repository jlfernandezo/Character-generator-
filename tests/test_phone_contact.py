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
