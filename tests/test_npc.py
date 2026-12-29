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

    def test_kit_keeps_dense_level_as_output(self):
        for caps in ([60000], [120000, 8000]):
            self.assertIsNone(npc.source_cap(caps, avatar_kit=True))

    def test_source(self):
        self.assertEqual(npc.source_cap([120000, 15000]), 120000)
        self.assertIsNone(npc.source_cap([45000, 8000]))


class Sms2Rig(unittest.TestCase):
    def test_preset_maps_every_bone(self):
        preset = json.loads(npc.rig_preset('sms2').read_text(encoding='utf8'))
        sys.path.insert(0, str(ROOT/'tests'))
        from test_joints import character
        bones, _, _ = character()
        self.assertEqual(set(preset['bones'])-{'Camera'}, set(bones))           # Camera: solo con --camera
        self.assertEqual(preset['parents'][preset['bones']['Camera']], preset['bones']['UpperChest'])
        bones = {**bones, 'Camera': (None, None, 'UpperChest')}
        self.assertEqual(sorted(preset['bones'].values()), sorted(preset['parents']))
        for ours, (_, _, parent) in bones.items():
            self.assertEqual(preset['parents'][preset['bones'][ours]], preset['bones'][parent] if parent else None)
        for axes in preset['axes'].values():
            self.assertAlmostEqual(sum(v*v for v in axes['z']), 1, places=3)

    def test_needs_npc(self):
        result = subprocess.run([sys.executable, '-B', str(ROOT/'scripts/create.py'), '--rig', 'sms2', '--out', 'x'],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('--rig requiere --npc', result.stderr)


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

    def test_sms2_rig(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'npc'
            subprocess.run([sys.executable, '-B', str(ROOT/'scripts/create.py'), '--preset', 'tomas', '--npc', '--rig', 'sms2',
                            '--npc-texture', '512', '--triangles', '5000', '--out', str(out)], check=True,
                           stdout=subprocess.DEVNULL)
            info = json.loads((out/'Tomas-control.json').read_text())[0]['npc']
            doc, _ = joints.read_glb(out/'Tomas-5000-npc.glb')
        self.assertEqual(info['rig'], 'sms2')
        self.assertTrue({'piel', 'ropa', 'zapatos', 'pelo'} <= set(info['meshes']))
        names = {n['name'] for n in doc['nodes']}
        self.assertTrue({'Esqueleto', 'pelvis', 'hand_l', 'ball_r'} <= names)
        self.assertNotIn('Hips', names)
        self.assertFalse(doc.get('animations'))


if __name__ == '__main__':
    unittest.main()
