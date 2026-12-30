import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from elbow_seams import pairs


class Elbow(unittest.TestCase):
    def test_same_side_and_material(self):
        parts = {('09 Mangas R', 'Piel'): 1, ('10 Antebrazos R', 'Piel'): 2,
                 ('09 Mangas L', 'Sarga verde petróleo'): 3,
                 ('09 Puño L', 'Sarga verde petróleo'): 4,
                 ('09 Puño R', 'Sarga verde petróleo'): 5,
                 ('09 Puño L', 'Puños'): 6, ('10 Antebrazos L', 'Piel'): 7}
        self.assertEqual(list(pairs(parts)), [(1, 2), (3, 4)])
