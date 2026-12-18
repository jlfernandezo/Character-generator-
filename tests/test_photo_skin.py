"""Generated calibration charts only. No portrait is required by the tests."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import photo_skin


class SkinProjection(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = dict(image='chart.png', eyes=[[70,100],[170,100]],
                        nose=[120,170], mouth=[120,200])
        self.chart = np.full((280,240,3),140,np.uint8)
        self.chart[145:153,56:64] = [85,60,55]

    def project(self, n=256, **kwargs):
        Image.fromarray(self.chart).save(self.root/'chart.png')
        cfg = self.root/'source.json'
        cfg.write_text(json.dumps(dict(self.cfg,**kwargs)))
        src = photo_skin.read(cfg)
        return photo_skin.project(src,(1.4,2.),np.full((n,n,3),225,np.uint8))

    def test_alignment_and_lod(self):
        for n in (256,512,1024):
            p = self.project(n)
            i,j = round(n*(.5+.98/8.4)), round(n*(.5-1.2/6.8))
            self.assertLess(p[i,j,1],195)
            self.assertTrue((p[i,-j]==225).all())
            self.assertTrue((p[-n//20:]==225).all())
            self.assertTrue((p[:,:n//6]==225).all())
            np.testing.assert_array_equal(p,self.project(n))

    def test_mask_and_alpha_do_not_leak(self):
        mask = np.full(self.chart.shape[:2],255,np.uint8)
        mask[145:153,56:64] = 0
        Image.fromarray(mask).save(self.root/'mask.png')
        self.assertTrue((self.project(mask='mask.png')==225).all())
        self.chart = np.dstack((self.chart,mask))
        self.assertTrue((self.project()==225).all())

    def test_constant_light_and_protected_regions(self):
        self.chart[:] = 155
        self.chart[99:103,68:73] = 70
        self.chart[199:204,115:126] = 95
        self.assertTrue((self.project()==225).all())

    def test_hard_mask_fades_inside(self):
        mask = np.full(self.chart.shape[:2],255,np.uint8)
        mask[:,:60] = 0
        Image.fromarray(mask).save(self.root/'mask.png')
        p = self.project(512,mask='mask.png')
        # Dark patch straddles the binary boundary at x = -1.2 eye units.
        i = round(511*(.5+.98/8.4))
        j = round(511*(.5-1.2/6.8))
        self.assertTrue((p[i,j-4:j+2]==225).all())
        self.assertTrue((self.project(512)[i,j]<200).all())

    def test_bad_input(self):
        for changes in (dict(eyes=[[170,100],[70,100]]), dict(mouth=[20,20]),
                        dict(nose=[-1,180]),dict(strength=2),dict(eyes=None)):
            with self.assertRaises(ValueError):
                self.project(**changes)
        Image.new('L',(240,280)).save(self.root/'empty.png')
        with self.assertRaises(ValueError):
            self.project(mask='empty.png')
