"""PBR transfer invariants, using a grayscale chart rather than a portrait."""
from pathlib import Path
import sys
import unittest
import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import dermis
import photo_skin


class PhotoPBR(unittest.TestCase):
    def setUp(self):
        self.n,self.orm = dermis.maps(7,384)
        self.chart = np.full((560,480,4),165,np.uint8)
        self.chart[:,:,3] = 255
        self.chart[275:320:4,100:175,:3] = 145
        pts = np.array([[140.,200.],[340.,200.],[240.,340.],[240.,400.]])
        self.frame = photo_skin.validate_points(pts,(480,560))

    def transfer(self, strength=.8):
        source = (Image.fromarray(self.chart),*self.frame,1.)
        return photo_skin.surface_detail(source,(1.4,2.),self.n,self.orm,strength)

    def test_bounded_normals_and_packed_channels(self):
        n,orm = self.transfer()
        np.testing.assert_allclose(np.linalg.norm(n.astype(float)/127.5-1,axis=2),1,atol=.008)
        np.testing.assert_array_equal(orm[:,:,::2],self.orm[:,:,::2])
        self.assertGreater(np.count_nonzero(n!=self.n),80)
        self.assertGreater(np.count_nonzero(orm!=self.orm),50)
        self.assertLessEqual(abs(orm.astype(int)-self.orm).max(),21)
        for a,b in [(n,self.n),(orm,self.orm)]:
            np.testing.assert_array_equal(a[:,200:],b[:,200:])
            np.testing.assert_array_equal(a[-23:],b[-23:])
        for a,b in zip((n,orm),self.transfer()):
            np.testing.assert_array_equal(a,b)

    def test_uniform_masked_and_disabled(self):
        def unchanged(strength):
            for a,b in zip(self.transfer(strength),(self.n,self.orm)):
                np.testing.assert_array_equal(a,b)
        unchanged(0)
        self.chart[275:320,100:175,3] = 0
        unchanged(1)
        self.chart[:,:,:3] = 152
        self.chart[:,:,3] = 255
        unchanged(1)
        for strength in (-.01,1.01,np.nan):
            with self.assertRaises(ValueError):
                self.transfer(strength)
