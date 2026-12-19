"""Chaleco reflectante: piezas, bandas de 5 cm como en EN ISO 20471 y siempre por encima de la ropa."""
import argparse
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import create
import geometry

VEST = '06 Chaleco'


def surfaces(**kw):
    out = {}
    for s, k, v, f in geometry.surfaces({**create.DEFAULT, **kw}, 10000):
        out.setdefault((s, k), []).append(v)
    return {key: np.concatenate(v) for key, v in out.items()}


def polar(p):
    """Angulo y radio alrededor de la vertical del centro del torso, y altura."""
    return np.arctan2(p[:, 0], p[:, 1]), np.hypot(p[:, 0], p[:, 1]), p[:, 2]


class Vest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.base = surfaces()
        cls.worn = surfaces(vest=True)

    def test_pieces(self):
        self.assertEqual(set(self.worn)-set(self.base),
                         {(VEST, 'Alta visibilidad'), (VEST, 'Ribete fluorescente'), (VEST, 'Cinta reflectante')})
        for key in self.base:
            np.testing.assert_array_equal(self.base[key], self.worn[key], str(key))

    def test_bands_of_five_centimetres(self):
        fabric = self.worn[(VEST, 'Alta visibilidad')]
        tape = self.worn[(VEST, 'Cinta reflectante')]
        hem = fabric[:, 2].min()
        # las dos bandas horizontales
        a = np.abs(np.arctan2(tape[:, 0], tape[:, 1]))
        front = tape[(tape[:, 2] < 118) & (a > 1.2) & (a < 2.2)]        # costados: ni tirantes ni cierre
        z = np.sort(np.unique(front[:, 2].round(2)))
        gaps = np.flatnonzero(np.diff(z) > 2.5)
        self.assertEqual(len(gaps), 1)
        low, high = (z[0], z[gaps[0]]), (z[gaps[0]+1], z[-1])
        for a, b in (low, high):
            self.assertAlmostEqual(b-a, 5.0, delta=.2)
        self.assertGreaterEqual(low[0]-hem, 5.0-.2)          # a 5 cm del ruedo
        self.assertGreaterEqual(high[0]-low[1], 5.0)         # 5 cm o mas entre bandas
        # los tirantes suben sobre el hombro
        self.assertGreater(tape[:, 2].max(), 146)

    def test_over_the_clothes(self):
        from scipy.interpolate import griddata
        fabric = self.worn[(VEST, 'Alta visibilidad')]
        cloth = np.concatenate([v for (s, k), v in self.worn.items() if s[:2] in ('05', '06') and s != VEST])
        for side in (-1, 1):
            f = fabric[np.sign(fabric[:, 0]) == side]
            c = cloth[(np.sign(cloth[:, 0]) == side) & (cloth[:, 2] > 96) & (cloth[:, 2] < 124)]
            ta, ra, za = polar(f)
            tc, rc, zc = polar(c)
            inside = (np.abs(tc) > .15) & (np.abs(tc) < 2.9)
            r = griddata(np.c_[ta, za], ra, np.c_[tc, zc][inside])
            out = np.nansum(rc[inside] > r+.05)
            self.assertLess(out / inside.sum(), .01)

    def test_over_any_layer(self):
        for outer in ('bomber', 'coat', 'none'):
            worn = surfaces(vest=True, outer=outer)
            self.assertIn((VEST, 'Cinta reflectante'), worn)

    def test_colour(self):
        options = dict(base=None, preset='mateo', accessories=None)
        options.update({key: None for key in create.DEFAULT})
        with self.assertRaises(ValueError):
            create.recipe(argparse.Namespace(**dict(options, vest_color='amarillo')))
        self.assertEqual(create.DEFAULT['vest_color'], 'd4ec1c')


if __name__ == '__main__':
    unittest.main()
