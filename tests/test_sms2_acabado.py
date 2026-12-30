import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from textile_finish import gloss_limit, is_fabric


class Finish(unittest.TestCase):
    def test_materials(self):
        self.assertTrue(is_fabric('Sarga verde petróleo.001'))
        self.assertLess(gloss_limit('Algodón'), gloss_limit('Piel'))
        for name in ('Cinta reflectante', 'Avellana', 'Cabello', 'Acero'):
            self.assertFalse(is_fabric(name))
            self.assertEqual(gloss_limit(name), 1)
