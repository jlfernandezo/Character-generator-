import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import create


class VestHem(unittest.TestCase):
    def test_tee_ease_at_hem(self):
        from shape import morph
        r = dict(create.DEFAULT, outer='none', top='tee', bottom='cargo', build=1.1)
        pts = np.array([[17., 0., 93.], [-17., 0., 93.], [17., 0., 118.]])
        bare = morph('05 Polera', pts, r)
        under = morph('05 Polera', pts, dict(r, vest=True))
        self.assertTrue((abs(under[:2, 0]) < abs(bare[:2, 0]) - 1).all())
        np.testing.assert_allclose(under[2], bare[2])
