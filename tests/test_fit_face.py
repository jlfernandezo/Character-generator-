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
            fit(dict(self.recipe,finish='classic'),reference())

    def test_without_face_rig(self):
        # Same controls as with the rig, measured with its lid model; the recipe keeps no rig.
        rigged, _ = fit(self.recipe,reference())
        plain, report = fit(dict(self.recipe,face_rig='none'),reference())
        self.assertEqual(plain['face_rig'],'none')
        self.assertEqual(report['lid_model'],'basic')
        self.assertEqual(dict(plain,face_rig='basic'),rigged)


class Outline(unittest.TestCase):
    """Face outline from detect_face.py: shape and height follow the eye-to-chin length."""

    def photo(self, recipe):
        from fit_face import predict_outline
        width, length = predict_outline(recipe)
        r = reference()
        r['outline'] = dict(sides=[[160-50*width,140.],[160+50*width,140.]], chin=[160.,100+100*length])
        return r

    def test_finds_a_longer_face(self):
        target = dict(DEFAULT, face_shape='long', face_height=1.05)
        start = dict(DEFAULT, face_shape='round')
        c, report = fit(start, self.photo(target))
        self.assertEqual(c['face_shape'], 'long')
        self.assertAlmostEqual(c['face_height'], 1.05, delta=.03)
        self.assertIn('face_shape', report['changed'])
        self.assertAlmostEqual(report['outline']['model'][1], report['outline']['photo'][1], delta=.02)
        validate(c)

    def test_locked_and_older_files(self):
        target = dict(DEFAULT, face_shape='long', face_height=1.05)
        c, report = fit(dict(DEFAULT, face_shape='round'), self.photo(target), {'face_shape', 'face_height'})
        self.assertEqual((c['face_shape'], c['face_height']), ('round', DEFAULT['face_height']))
        c, report = fit(DEFAULT, reference())
        self.assertNotIn('outline', report)

    def test_rejects_cropped_outline(self):
        r = reference()
        r['outline'] = dict(sides=[[150.,140.],[170.,140.]], chin=[160.,400.])
        with self.assertRaises(ValueError):
            fit(DEFAULT, r)
