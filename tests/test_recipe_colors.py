"""Colores de gorra y bolsos, emblemas opcionales, melena y sentido de caras de los tirantes del chaleco."""
import argparse
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import create
import geometry


def recipe(**changes):
    options = dict(base=None, preset='mateo', accessories=None, npc=False)
    options.update({key: None for key in create.DEFAULT})
    options.update(changes)
    return create.recipe(argparse.Namespace(**options))


def surfaces(**kw):
    return [(s, k, np.asarray(v), f) for s, k, v, f in geometry.surfaces({**create.DEFAULT, **kw}, 10000)]


class Recipe(unittest.TestCase):
    def test_colors_and_badges(self):
        done = recipe(cap=True, cap_color='c8161d', cap_badge=False, backpack_color='26272a', bag_badge=False)
        self.assertEqual((done['cap_color'], done['cap_badge']), ('c8161d', False))
        self.assertEqual((done['backpack_color'], done['bag_badge']), ('26272a', False))
        with self.assertRaises(ValueError):
            recipe(purse_color='rojo')

    def test_bob_is_a_cut(self):
        self.assertEqual(recipe(cut='bob')['cut'], 'bob')
        with self.assertRaises(ValueError):
            recipe(cut='melena')


class Geometry(unittest.TestCase):
    def test_plain_cap_drops_only_the_badge(self):
        with_badge = [s for s in surfaces(cap=True) if s[0].startswith('ACC/cap')]
        plain = [s for s in surfaces(cap=True, cap_badge=False) if s[0].startswith('ACC/cap')]
        self.assertTrue(any(s[0].endswith('/visor') for s in plain))
        self.assertTrue(any(k.startswith('Marfil') for _, k, _, _ in with_badge))
        self.assertFalse(any(k.startswith('Marfil') for _, k, _, _ in plain))

    def test_bob_falls_to_the_jaw(self):
        # más bajo que el corte corto, sin llegar a los hombros
        low = {cut: min(v[:, 2].min() for s, _, v, _ in surfaces(cut=cut, sex='female', beard=False) if s == '03 Cabello')
               for cut in ('short', 'bob')}
        self.assertLess(low['bob'], low['short']-1)


if __name__ == '__main__':
    unittest.main()
