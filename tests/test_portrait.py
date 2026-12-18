"""Color stays on the mesh under animation, across seeds and across scales."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from portrait import pigment, iris_color


class Complexion(unittest.TestCase):
    def test_iris_rings_follow_eye_color_and_scale(self):
        eye = np.array([.03,-.1,1.55])
        t = np.linspace(0,2*np.pi,88,endpoint=False)
        xyz = eye + .005*np.stack((np.cos(t),np.zeros_like(t),np.sin(t)),axis=1)
        blue = [.035,.12,.28]
        rings = []
        for key in ('Limbo','Avellana','Miel'):
            c = iris_color(key,xyz,eye,blue,17)
            np.testing.assert_allclose(c,iris_color(key,xyz*.91,eye*.91,blue,17))
            self.assertTrue((c[:,2] > c[:,0]).all())
            self.assertGreater(c[:,2].std(),.008)
            rings.append(c.mean())
        self.assertLess(rings[0],rings[1])
        self.assertLess(rings[1],rings[2])
        self.assertLess(rings[2],1.4*rings[1])

    def test_local_tone(self):
        eye = np.array([.03, -.1, 1.55])
        xyz = eye + .03*np.array([[.27, .1, -.76], [-1., .1, 1.], [0., .1, .15]])
        for skin in ([.22, .075, .041], [.68, .32, .21]):
            colors = pigment('Piel', xyz, skin, eye, 1.49, 5)
            np.testing.assert_allclose(colors, pigment('Piel', xyz*.88, skin, eye*.88, 1.49*.88, 5))
            self.assertGreater(colors[0, 0]/colors[0, 1], colors[1, 0]/colors[1, 1])
            self.assertLess(colors[2].mean(), colors[1].mean())

    def test_stable_and_in_range(self):
        eye = np.array([.03, -.1, 1.55])
        xyz = np.tile(eye, (80, 1))
        for key in ('Piel', 'Cabello', 'Barba', 'Labio', 'Esclerótica', 'Avellana'):
            def sample():
                return pigment(key, xyz, [1., .42, .0], eye, 1.49, 22)
            c = sample()
            self.assertTrue(((0 <= c) & (c <= 1)).all())
            np.testing.assert_array_equal(c, sample())
