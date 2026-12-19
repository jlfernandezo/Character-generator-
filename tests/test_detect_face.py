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


class SkinMask(unittest.TestCase):
    def test_beard_and_background_are_left_out(self):
        from PIL import Image, ImageDraw
        from detect_face import skin_mask, FACE_OVAL, SKIN_SAMPLES
        size = 400
        im = Image.new('RGB', (size, size), (225, 222, 215))
        draw = ImageDraw.Draw(im)
        draw.ellipse([100, 60, 300, 340], fill=(196, 146, 121))
        draw.rectangle([100, 250, 300, 340], fill=(30, 27, 26))      # beard
        p = np.full((478, 2), 200.)
        t = np.linspace(0, 2*np.pi, len(FACE_OVAL), endpoint=False)
        p[FACE_OVAL] = np.column_stack((200+100*np.sin(t), 200-140*np.cos(t)))
        p[[468, 473]] = [[160, 170], [240, 170]]
        p[[13, 14]] = [[200, 262], [200, 266]]
        p[SKIN_SAMPLES] = [[200, 200], [200, 215], [200, 225], [200, 95], [150, 220], [250, 220]]
        mask, tone = skin_mask(im, p)
        m = np.asarray(mask)
        self.assertGreater(m[110, 200], 200)       # forehead
        self.assertLess(m[300, 200], 30)           # beard
        self.assertLess(m[20, 20], 30)             # background
        self.assertLess(m[170, 160], 30)           # eye
        self.assertEqual(tone, 'c49279')


class BeardReach(unittest.TestCase):
    def test_dark_hair_below_the_chin(self):
        from PIL import Image, ImageDraw
        from detect_face import beard_reach, SKIN_SAMPLES
        p = np.full((478, 2), 200.)
        p[[468, 473]] = [[150, 150], [250, 150]]
        p[SKIN_SAMPLES] = [[200, 200], [200, 210], [200, 220], [200, 100], [160, 220], [240, 220]]
        p[152] = [200, 300]
        im = Image.new('RGB', (400, 420), (200, 150, 125))
        draw = ImageDraw.Draw(im)
        draw.rectangle([150, 280, 250, 325], fill=(30, 26, 25))     # beard: 25 px below the chin point
        self.assertAlmostEqual(beard_reach(im, p), .24, delta=.03)
        draw.rectangle([0, 280, 400, 420], fill=(20, 20, 20))       # beard on a black collar: unknown
        self.assertIsNone(beard_reach(im, p))
        clean = Image.new('RGB', (400, 420), (200, 150, 125))
        self.assertIsNone(beard_reach(clean, p))
