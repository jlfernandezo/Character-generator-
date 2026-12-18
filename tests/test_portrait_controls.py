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
        self.assertGreater(fuller[3,0],base[3,0]+.5)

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
        for knob,layer in [('beard_line','Vello de barba'),('moustache_fullness','Vello de barba'),
                           ('forelock_drop','Hebras')]:
            changed = layers(**{knob:1.})
            for key in base:
                if key == layer:
                    self.assertGreater(np.max(abs(changed[key]-base[key])),.1)
                else:
                    np.testing.assert_array_equal(changed[key],base[key])
