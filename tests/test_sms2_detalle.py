import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import os
from unittest.mock import patch
import create
import geometry


class Preview(unittest.TestCase):
    def test_hair_is_opt_in(self):
        def count(value):
            with patch.dict(os.environ, SMS2_CLOSE_PREVIEW=value):
                return sum(len(v) for s,k,v,f in geometry.surfaces(create.DEFAULT, 14000)
                           if k == 'Hebras')
        self.assertGreater(count('1'), count('0'))

    def test_static_eye_topology_is_opt_in(self):
        import npc_eyes
        for flag in ('0', '1'):
            with patch.dict(os.environ, SMS2_CLOSE_PREVIEW=flag):
                face = {k: v for s,k,v,f in geometry.surfaces(create.DEFAULT, 14000)
                        if s == '01 Rostro'}
            if flag == '0':
                self.assertIn('Esclerótica', face)
            else:
                self.assertNotIn('Pupila', face)
                self.assertEqual(len(face['Avellana']), len(npc_eyes.coordinates()))
                self.assertTrue(np.isfinite(face['Avellana']).all())

    def test_eye_strip_and_colour_controls(self):
        import npc_eyes
        for size in (512, 1024, 2048):
            h,w,scale,uv = npc_eyes.layout(size)
            self.assertTrue((uv[:,1] > 1-h/size).all())
            self.assertTrue((uv[:,1] < 1).all())
            left, right = np.split(uv[:,0], 2)
            self.assertLess(left.max(), w/size)
            self.assertGreater(right.min(), w/size)
            self.assertLess(right.max(), 2*w/size)
        rgb = [.1,.08,.03]
        x = np.array([-.055,.235,.70])
        colour = npc_eyes.eye_colour(x,.058,1,rgb,1,1)
        self.assertTrue(np.all(np.diff(colour.mean(axis=1)) > 0))
        dilated = npc_eyes.eye_colour(x,.058,1,rgb,1,1.35)
        self.assertLess(dilated[1].mean(), colour[1].mean())

    def test_eye_paint_does_not_overwrite_the_body(self):
        import npc_eyes
        size = 512
        atlas = np.full((size,size,4), -1., np.float32)
        height, width, _, _ = npc_eyes.layout(size)
        npc_eyes.paint(atlas, size, ([.17,.11,.08],1.,1.))
        self.assertTrue((atlas[:-height] == -1).all())
        self.assertTrue((atlas[:,2*width:] == -1).all())
        rgb = atlas[-height:,:2*width,:3]
        self.assertTrue(np.isfinite(rgb).all())
        self.assertGreater(rgb.max(), .8)
        self.assertLess(rgb.min(), .01)

    def test_lid_follows_aperture_and_fades_at_temples(self):
        import npc_eyes
        x,z = npc_eyes.panel(1)
        panel = np.stack([x,np.zeros_like(x),z],-1)
        shade = npc_eyes.lid_shading(np.array([3.12, 6.]), np.full(2,z[-1,9]),panel)
        self.assertLess(shade[0].mean(), .35)
        np.testing.assert_allclose(shade[1], 1.)
