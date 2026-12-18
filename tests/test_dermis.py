import sys
import unittest
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import dermis
from create import DEFAULT
from geometry import surfaces


class Skin(unittest.TestCase):
    def test_maps_in_tangent_space(self):
        size = 384
        normal, surface = dermis.maps(22, size)
        self.assertEqual(normal.shape, (size,size,3))
        self.assertEqual(normal.dtype, np.uint8)
        length = np.linalg.norm(normal.astype(float)/127.5-1, axis=2)
        np.testing.assert_allclose(length, 1., atol=.008)
        self.assertGreater(normal[:, :, 0].std(), 5)
        self.assertGreater(normal[-13:, :, 0].std(), 4)
        self.assertFalse(surface[:,:,2].any())
        def mean(x,z,channel):
            u,v = int((.5+x/6.8)*size),int((.5-z/8.4)*size)
            return surface[v-6:v+6,u-6:u+6,channel].mean()
        self.assertGreater(mean(1.2,-.96,1),mean(0,-.6,1)+25)
        self.assertGreater(mean(2.5,-.28,0),mean(0,1.,0)+25)
        np.testing.assert_array_equal(normal,dermis.maps(22,size)[0])

    def test_crease_fades_and_stays_registered(self):
        # sin(pi) can be negative for float32. A fractional power would
        # otherwise corrupt the lower face and the lip strip.
        x = np.linspace(-2.,2.,401,dtype=np.float32)
        z = np.array([0.,-1.07,-1.65,-2.5,-3.99],np.float32)[:,None]
        with np.errstate(invalid='raise'):
            groove, roll, trough = dermis.folds(x,z,31)
        for channel in (groove,roll,trough):
            self.assertTrue(np.isfinite(channel).all())
        self.assertLess(groove[[0,1,3,4]].max(),1.e-6)
        self.assertGreater(groove[2].max(),.85)
        self.assertGreater(roll[2,200:].argmax(),groove[2,200:].argmax())
        # Changing sampling density must not move landmarks.
        coarse = dermis.folds(x[::4],z,31)
        for a,b in zip((groove,roll,trough),coarse):
            np.testing.assert_allclose(a[:,::4],b,atol=1.e-6)

    def test_neck_and_lids(self):
        def parts(finish):
            return {k if s.startswith('01') else s:v for s,k,v,_ in
                    surfaces(dict(DEFAULT, finish=finish, face_rig='basic'),30000)}
        a,b = parts('classic'),parts('natural')
        self.assertIn('Menisco', b)
        self.assertNotIn('Menisco', a)
        delta = b['04 Cuello']-a['04 Cuello']
        self.assertGreater(abs(delta).max(), .20)
        self.assertLess(abs(delta).max(), .65)
        self.assertEqual(abs(delta[:,2]).max(), 0.)
        dz = b['Labio'][:,2]-a['Labio'][:,2]
        self.assertGreater(dz.max(),.02)
        self.assertLess(dz.min(),-.02)
        self.assertLess(abs(dz).max(),.1)

    def test_pigment_identity_across_resolutions(self):
        from PIL import Image
        high = dermis.complexion(75,1024)
        low = dermis.complexion(75,256)
        self.assertEqual(low.shape,(256,256,3))
        self.assertEqual(low.dtype,np.uint8)
        np.testing.assert_array_equal(low,Image.fromarray(high).resize((256,256),Image.Resampling.LANCZOS))
        self.assertFalse(np.array_equal(low,dermis.complexion(92,256)))
        self.assertLess(low[120:125,161:170].mean(),low[85:95,120:130].mean())

    def test_rest_lids_preserve_full_blink(self):
        import face
        for side, sign in [('Left',1),('Right',-1)]:
            p = np.array([[sign*3.12,8.4,.59]])
            delta = face.field('eyeBlink'+side,p,'Piel')
            src = p+face.D
            rest = src.copy()
            data = dict(jaw={},morphs={})
            face.attach(data,'01 Rostro','Piel',src,rest,{'finish':'natural'},lambda _,v,r:v)
            blink = data['morphs']['01 Rostro|Piel']['eyeBlink'+side]
            self.assertLess(rest[0,2],src[0,2]-.1)
            np.testing.assert_allclose(rest+blink['d'],src+delta,atol=.00011)
