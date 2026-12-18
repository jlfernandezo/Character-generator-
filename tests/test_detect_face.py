"""The optional detector model is not required to test its interface."""
import sys
from pathlib import Path
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from detect_face import reference


class Detector(unittest.TestCase):
    def setUp(self):
        self.p = np.full((478,2),100.)
        self.p[[468,473,2,13,14]] = [[60,60],[140,64],[100,117],[100,139],[100,143]]

    def test_anchor_order_and_lip_midpoint(self):
        r = reference(self.p,(200,200))
        self.assertEqual(r['eyes'],[[60,60],[140,64]])
        self.assertEqual(r['mouth'],[100,141])
        self.assertEqual(r['nose'],[100,117])
        self.assertEqual(r['features']['lip_gap'],[[100,139],[100,143]])

    def test_invalid_landmarks(self):
        for p in (self.p[:468],self.p*np.nan,self.p+300):
            with self.assertRaises(ValueError):
                reference(p,(200,200))
        self.p[2,0] = 170
        with self.assertRaises(ValueError):
            reference(self.p,(200,200))
