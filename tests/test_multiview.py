"""Analytic camera fixtures. Tests need neither photos nor MediaPipe."""
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from create import DEFAULT
from multiview import KEYS, fit, profile, triangulate


def view(depths,yaw,roll=0.,scale=130.):
    a,b = np.radians([yaw,roll])
    rotation = np.array([[np.cos(b),-np.sin(b)],[np.sin(b),np.cos(b)]])
    def project(x,y,z):
        return (np.array([x*np.cos(a)+y*np.sin(a),z]) @ rotation*scale+500).tolist()
    points = [project(.01,.1,0.)]+[project(.01,.1+d,z) for d,z in
                                    zip(depths,[.3,.6,1.1,1.6])]
    return dict(yaw=yaw,profile=points,features=dict(
        eye_left=[project(x,0,0) for x in [-.7,-.3]],
        eye_right=[project(x,0,0) for x in [.3,.7]],
        lip_gap=[points[3],points[3]]))


class MultiView(unittest.TestCase):
    def setUp(self):
        self.c = dict(DEFAULT,face_rig='basic')
        self.d = profile(dict(self.c,tip_depth=1.065,bridge_curve=.97,
                              mouth_depth=.94,chin_depth=1.09))
        self.front = view(self.d,0)
        self.sides = [view(self.d,-35,7,210),view(self.d,25,-11,80)]

    def test_similarity_and_frontal_asymmetry(self):
        for s in (self.sides,self.sides[:1],self.sides[1:]):
            np.testing.assert_allclose(triangulate(self.front,s),self.d,atol=1.e-8)

    def test_recovery_and_locks(self):
        c,r = fit(self.c,self.front,self.sides,locked={'mouth_depth'})
        self.assertLess(np.linalg.norm(profile(c)-self.d),np.linalg.norm(profile(self.c)-self.d))
        self.assertEqual(c['mouth_depth'],self.c['mouth_depth'])
        self.assertEqual(r['views'],3)
        for k in self.c:
            if k not in KEYS:
                self.assertEqual(self.c[k],c[k])
        for k in KEYS:
            self.assertLessEqual(abs(c[k]-self.c[k]),.075001)

    def test_same_reference_calibrates_to_identity(self):
        c,r = fit(self.c,self.front,self.sides,calibration=[self.front,*self.sides])
        self.assertEqual(c,self.c)
        self.assertEqual(r['changed'],[])
        with self.assertRaises(ValueError):
            fit(self.c,self.front,self.sides,calibration=[self.front,*reversed(self.sides)])

    def test_makehuman_root_and_tip_follow_export(self):
        from unittest.mock import patch
        r = dict(self.c, makehuman=True, face_rig="none")
        with patch("mh_finish.tile", return_value=np.full((396,300), 128.)):
            target = profile(dict(r, tip_depth=1.06, bridge_curve=.96))
            sides = [view(target, -35), view(target, 31)]
            fitted, report = fit(r, view(target, 0), sides)
            self.assertLess(np.linalg.norm(profile(fitted)-target),
                            np.linalg.norm(profile(r)-target))
            self.assertEqual(report["views"], 3)
            self.assertEqual(fitted["face_rig"], "none")

    def test_reject_unusable_photos(self):
        bad_gap = view(self.d,-35)
        bad_gap['features']['lip_gap'][1] = [400,650]
        for sides in ([],[self.front],self.sides*2,[self.sides[0]]*2,
                      [dict(self.sides[0],yaw=35)],[view(self.d,80)],
                      [bad_gap],[{}],[dict(self.sides[0],profile=[[1,np.nan]]*5)]):
            with self.assertRaises(ValueError):
                triangulate(self.front,sides)
