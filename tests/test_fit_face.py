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

    def test_makehuman_nose_to_mouth_interval(self):
        recipe = dict(self.recipe, makehuman=True, smile=.8)
        ref = reference()
        def interval(r):
            y = predict(r)
            return y[5]-y[3]
        expected = (ref['mouth'][1]-ref['nose'][1])/100
        fitted, _ = fit(recipe,ref)
        self.assertLess(abs(interval(fitted)-expected),abs(interval(recipe)-expected))
        locked, _ = fit(recipe,ref,{'mouth_height','nose_height'})
        for k in ('mouth_height','nose_height'):
            self.assertEqual(locked[k],recipe[k])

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
    """Face outline from detect_face.py: length, eye width and width ratios at nose, mouth and jaw."""

    def photo(self, recipe, **outline):
        from fit_face import predict_outline
        length, eye, nose, mouth, jaw = predict_outline(recipe)
        r = reference()
        ny, my = (179-100)/100, (217-100)/100
        jy = (my+length)/2
        half = lambda y, w: [(160-50*w, 100+100*y), (160+50*w, 100+100*y)]
        rows = [half(-1., eye*.8), half(0., eye), half(ny, eye*nose), half(my, eye*mouth), half(jy, eye*jaw)]
        left = [row[0] for row in rows]
        right = [row[1] for row in rows]
        contour = left+[(160., 100+100*length)]+right[::-1]
        r['outline'] = dict(contour=contour, chin=[160., 100+100*length], **outline)
        return r

    def test_matches_a_longer_fuller_face(self):
        target = dict(DEFAULT, face_shape='long', face_height=1.05, lower_cheek=1.06)
        photo = self.photo(target)
        c, report = fit(dict(DEFAULT, face_shape='round'), photo)
        model, seen = report['outline']['model'], report['outline']['photo']
        for key in ('largo', 'nariz', 'boca', 'mandibula'):
            self.assertAlmostEqual(model[key], seen[key], delta=.02, msg=key)
        self.assertNotEqual(c['face_shape'], 'round')
        self.assertIn('face_shape', report['changed'])
        validate(c)

    def test_locked_and_older_files(self):
        target = dict(DEFAULT, face_shape='long', face_height=1.05)
        locked = {'face_shape', 'face', 'face_height', 'lower_cheek', 'cheeks', 'jaw'}
        c, _ = fit(dict(DEFAULT, face_shape='round'), self.photo(target), locked)
        self.assertEqual({k: c[k] for k in locked}, {k: dict(DEFAULT, face_shape='round')[k] for k in locked})
        c, report = fit(DEFAULT, reference())
        self.assertNotIn('outline', report)

    def test_rejects_cropped_outline(self):
        r = reference()
        r['outline'] = dict(contour=[[150.,140.],[170.,140.],[170.,400.],[150.,400.]]*3, chin=[160.,400.])
        with self.assertRaises(ValueError):
            fit(DEFAULT, r)

    def test_beard_volume_from_the_photo(self):
        from fit_face import BEARD_DROP, BEARD_GAIN
        bearded = dict(DEFAULT, beard=True)
        c, report = fit(bearded, self.photo(bearded, beard_below=.2))
        iod = 6.404  # cm, default head
        self.assertAlmostEqual(c['beard_volume'], (.2*iod-BEARD_DROP)/BEARD_GAIN, delta=.05)
        self.assertIn('beard_volume', report['changed'])
        c, _ = fit(dict(DEFAULT, beard=False), self.photo(bearded, beard_below=.2))
        self.assertEqual(c['beard_volume'], 0.)
        c, _ = fit(bearded, self.photo(bearded, beard_below=.2), {'beard_volume'})
        self.assertEqual(c['beard_volume'], 0.)

    def test_glasses_leave_the_eyes(self):
        r = reference()
        r['features']['eye_left'] = [[120.,130.],[150.,130.]]   # eyes look small through lenses
        r['features']['eye_right'] = [[120.,130.],[150.,130.]]
        plain, _ = fit(DEFAULT, r)
        worn, report = fit(dict(DEFAULT, glasses=True), r)
        self.assertLess(plain['eye_size'], DEFAULT['eye_size'])
        self.assertEqual((worn['eye_size'], worn['lid_rest']), (DEFAULT['eye_size'], DEFAULT['lid_rest']))
        self.assertTrue(report['glasses_guard'])
