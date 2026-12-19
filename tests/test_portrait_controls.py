"""Portrait controls must survive a change of mesh density or expression."""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from create import DEFAULT
import faces
import face
import geometry
import groom


class PortraitControls(unittest.TestCase):
    def test_front_landmarks(self):
        p = np.array([[2.1,12.,167.],[-1.,12.,160.3],[-1.,10.,155.4],
                      [5.4,7.,160.7],[-7.4,7.,160.7]])
        def adjust(**changes):
            return faces.sculpt(p, {**DEFAULT, **changes})
        base = adjust()
        long = adjust(midface_length=1.12)
        np.testing.assert_allclose(base[[0,2]],long[[0,2]])
        self.assertLess(long[1,2],base[1,2]-.7)
        fuller = adjust(lower_cheek=1.1)
        np.testing.assert_array_equal(base[:3,::2],fuller[:3,::2])
        # Smooth depth falloff under 0.05 mm at the central landmarks.
        np.testing.assert_allclose(base[:3,1],fuller[:3,1],atol=.005)
        self.assertAlmostEqual(fuller[3,0]+fuller[4,0],-2.)
        # Full cheeks retain their forward projection without widening the jaw
        # as much as the other profiles do.
        gain = fuller[3,0]-base[3,0]
        self.assertTrue(.36 < gain < .48, gain)
        self.assertGreater(fuller[3,1],base[3,1]+.07)
        for profile in faces.PROFILES.keys() - {'oval'}:
            delta = adjust(face_shape=profile, lower_cheek=1.1)-adjust(face_shape=profile)
            self.assertAlmostEqual(delta[3,0],.64)
            self.assertAlmostEqual(delta[3,1],fuller[3,1]-base[3,1])

    def test_oval_with_full_cheeks_and_wide_jaw(self):
        # Lateral samples from the design head, cheekbone down to chin.
        p = np.array([[6.31,2.95,165.], [5.55,3.7,160.6],
                      [5.2,4.7,158.7], [4.5,5.9,157.5]])
        for sex in ('female','male'):
            cfg = dict(DEFAULT, sex=sex, face_shape='oval', lower_cheek=1.1,
                       jaw=1.06, cheeks=1.05, chin_width=1.1)
            skin = geometry.head_chain('01 Rostro',p,cfg)
            beard = geometry.head_chain('02 Barba y bigote',p,cfg)
            np.testing.assert_allclose(skin,beard)
            ratios = skin[:,0]/skin[0,0]
            self.assertTrue(np.all(np.diff(ratios)<0),ratios)
            self.assertTrue(.88 < ratios[1] < .96,ratios)
            self.assertTrue(.77 < ratios[2] < .88,ratios)
            self.assertTrue(.68 < ratios[3] < .79,ratios)

    def test_lid_rest_only_changes_open_position(self):
        for side, sign in [('Left',1),('Right',-1)]:
            source = face.D+np.array([[sign*3.12,8.4,.59]])
            def pose(amount):
                data = dict(jaw={},morphs={})
                rest = source.copy()
                face.attach(data,'01 Rostro','Piel',source,rest,
                            dict(DEFAULT,lid_rest=amount),lambda _,v,r:v)
                blink = data['morphs']['01 Rostro|Piel']['eyeBlink'+side]
                return rest,rest+blink['d']
            high,closed = pose(0.)
            low,also_closed = pose(.36)
            self.assertLess(low[0,2],high[0,2]-.18)
            np.testing.assert_allclose(also_closed,closed,atol=.00011)

    def test_gray_keeps_strands_and_opacity(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'atlas.png'
            def paint(amount):
                groom.paint(dict(DEFAULT,hair_gray=amount),10000,path)
                with Image.open(path) as im:
                    return np.array(im)
            dark,gray = paint(0.),paint(.75)
            np.testing.assert_array_equal(dark[:,:,3],gray[:,:,3])
            self.assertGreater(gray[:,:,:3].mean(),dark[:,:,:3].mean()+8)

    def test_beard_and_fringe_are_independent(self):
        def layers(**changes):
            return {k:v for s,k,v,_ in geometry.surfaces(dict(DEFAULT,**changes),30000)
                    if k in ('Vello de barba','Hebras','Piel') and s[:2] in ('01','02','03')}
        base = layers()
        for knob,layer in [('beard_line','Vello de barba'),('moustache_fullness','Vello de barba'),('beard_volume','Vello de barba'),
                           ('forelock_drop','Hebras')]:
            changed = layers(**{knob:1.})
            for key in base:
                if key == layer and changed[key].shape != base[key].shape:
                    # beard_volume adds an inner layer of cards under the thickened beard.
                    self.assertGreater(len(changed[key]),len(base[key]))
                elif key == layer:
                    self.assertGreater(np.max(abs(changed[key]-base[key])),.1)
                else:
                    np.testing.assert_array_equal(changed[key],base[key])
