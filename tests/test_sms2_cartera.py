import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import create
import atlas


class Purse(unittest.TestCase):
    def test_strap_clears_morphed_back(self):
        r = dict(create.DEFAULT, outer='coat')
        z = np.linspace(96., 150., 300)
        strap = np.column_stack((z*0, z*0-10, z))
        coat = strap - [0, 9, 0]
        args = ('return', [-2, 96], [2, 150], strap, -1, False, r)
        original = atlas.sheet(*args)[0]
        points, faces, uv = atlas.sheet(*args, coat)
        self.assertEqual(len(original), 10)
        self.assertTrue(all(y < -19 for x,y,h in points if 110 < h < 145))
        self.assertEqual(points[0], original[0])
        self.assertEqual(len(points), len(uv))
        self.assertLessEqual(len(faces)*2+16, 80)
