"""NPC variant: recipe limits, GLB patching and, with Blender, a full 6000-triangle build."""
import argparse
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import create
import joints
import npc


def recipe(**changes):
    options = dict(base=None, preset='mateo', accessories=None, npc=False)
    options.update({key: None for key in create.DEFAULT})
    options.update(changes)
    return create.recipe(argparse.Namespace(**options))


class Limits(unittest.TestCase):
    def test_low_budgets_only_for_npc(self):
        with self.assertRaises(ValueError):
            recipe(triangles=[6000])
        self.assertEqual(recipe(triangles=[6000, 12000], npc=True)['triangles'], [12000, 6000])
        with self.assertRaises(ValueError):
            recipe(triangles=[npc.MIN_TRIANGLES-1], npc=True)

    def test_source(self):
        self.assertEqual(npc.source_cap([120000, 15000]), 120000)
        self.assertIsNone(npc.source_cap([45000, 8000]))


class Files(unittest.TestCase):
    def test_image_size(self):
        for kind in ('PNG', 'JPEG'):
            data = io.BytesIO()
            Image.new('RGB', (64, 32)).save(data, kind)
            self.assertEqual(tuple(npc._image_size(data.getvalue())), (64, 32))

    def test_patch_masks_cutouts(self):
        doc = dict(asset=dict(version='2.0'), scenes=[dict(nodes=[])], scene=0, nodes=[],
                   materials=[dict(name='NPC · cuerpo'), dict(name='Vello · fibras', alphaMode='BLEND')])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'x.glb'
            joints.write_glb(path, doc, [])
            npc.patch(path, dict(joints={}))
            out, _ = joints.read_glb(path)
        self.assertNotIn('alphaMode', out['materials'][0])
        self.assertEqual((out['materials'][1]['alphaMode'], out['materials'][1]['alphaCutoff']), ('MASK', .5))
        self.assertIn('joint_limits', out['scenes'][0]['extras'])


@unittest.skipUnless(shutil.which('blender'), 'requiere Blender en PATH')
class Build(unittest.TestCase):
    def test_npc_level(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'npc'
            subprocess.run([sys.executable, '-B', str(ROOT/'scripts/create.py'), '--preset', 'ana', '--npc',
                            '--npc-texture', '512', '--triangles', '6000', '--out', str(out)], check=True,
                           stdout=subprocess.DEVNULL)
            report = json.loads((out/'Ana-control.json').read_text())[0]
            self.assertTrue((out/'Ana-6000-npc.glb').exists())
            self.assertTrue((out/'Ana-6000-npc.png').exists())
            self.assertFalse(any(out.glob('_fuente*')))
        info = report['npc']
        self.assertLessEqual(info['triangles'], 6000)
        self.assertEqual(info['texture'], 512)
        self.assertEqual(info['materials'][0], 'NPC · cuerpo')
        self.assertLessEqual(info['draw_calls'], 3)


if __name__ == '__main__':
    unittest.main()
