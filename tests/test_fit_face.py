import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from create import DEFAULT
from controls import validate
from fit_face import measurements, fit, predict


def reference():
    def pair(length):
        return [[120.,130.],[120.+length,130.]]
    return dict(eyes=[[110.,100.],[210.,100.]], nose=[160.,179.],mouth=[160.,217.],
                features={k:pair(v) for k,v in zip(
                    ('eye_left','eye_right','lid_left','lid_right','nose_wings','lip_corners','lip_gap'),
                    (41,40,13,13,64,78,1))})


class Fit(unittest.TestCase):
    def setUp(self):
        self.recipe = dict(DEFAULT,face_rig='basic')

    def test_constrained_fit(self):
        r = reference()
        target,_ = measurements(r)
        c,report = fit(self.recipe,r,{'eye_size'})
        self.assertTrue(report['changed'])
        self.assertEqual(c['eye_size'],self.recipe['eye_size'])
        for key in ('jaw','chin_width','face_shape','seed','height','hair'):
            self.assertEqual(c[key],self.recipe[key])
        self.assertLess(np.linalg.norm(predict(c)-target),np.linalg.norm(predict(self.recipe)-target))
        validate(c)

    def test_guard(self):
        r = reference()
        r['features']['lip_gap'] = [[150,210],[150,230]]
        c,report = fit(self.recipe,r)
        self.assertTrue(report['expression_guard'])
        for key in ('mouth','mouth_height','lid_rest','midface_length'):
            self.assertEqual(c[key],self.recipe[key])

    def test_reject_incomplete_or_invalid(self):
        for bad in (None,{},dict(reference(),features={}),dict(reference(),eyes=[])):
            with self.assertRaises(ValueError):
                fit(self.recipe,bad)
        with self.assertRaises(ValueError):
            fit(dict(self.recipe,face_rig='none'),reference())
