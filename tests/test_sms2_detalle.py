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
