import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import create
import geometry


class Scarf(unittest.TestCase):
    def test_two_turns_have_outward_normals(self):
        r = dict(create.DEFAULT, outer='coat', top='turtleneck', scarf=True)
        v, faces = next((v, f) for s,k,v,f in geometry.surfaces(r, 14000) if s=='06 Bufanda')
        self.assertTrue(np.isfinite(v).all())
        for start in (0, 126):
            ring = v[start:start+126].reshape(7, 18, 3)
            np.testing.assert_allclose(ring[0], ring[-1], atol=1e-6)
            n = np.cross(ring[0,1]-ring[0,0], ring[1,0]-ring[0,0])
            self.assertGreater(n[2], 0)
