"""Game NPC variant of a level: run the bake in Blender, patch and verify the GLB.

The NPC keeps the level's skeleton, weights, clips and morphs, and replaces its
dozens of materials with one baked texture set (colour, normals, occlusion and
roughness). Alpha-tested parts stay separate and switch to alpha MASK, which needs
no sorting when many characters overlap.
"""
import json, subprocess, struct
from pathlib import Path
import numpy as np
import joints
from face import MORPHS

ROOT = Path(__file__).resolve().parent
TEXTURES = (512, 1024, 2048)
MIN_TRIANGLES = 4000
SOURCE = 100000
# Skeletons of other games the NPC can be exported with (presets/<name>_rig.json).
RIGS = ('sms2',)


def rig_preset(name):
    return ROOT.parent/'presets'/(name+'_rig.json')
# Below this the generator only allows NPC levels: their look comes from the bake.
REGULAR_MIN = 10000


def source_cap(caps, *, avatar_kit=False):
    """Densest requested level if it is detailed enough, else an internal 100k build."""
    # The source skips game mesh processing and morph export. Keep it internal for kits.
    if avatar_kit:
        return None
    return caps[0] if caps[0] >= 60000 else None


def bake(blender, level_blend, source_blend, out_glb, size, preview=None, rig=None):
    cmd = [blender, '-b', str(level_blend), '--factory-startup', '--disable-autoexec', '-t', '6',
           '--python-exit-code', '1', '-P', str(ROOT/'npc_bake.py'), '--',
           str(out_glb), str(source_blend), str(size)]+([str(preview)] if preview else [])
    if rig:
        cmd += ['--rig', str(rig_preset(rig))]
    log = Path(out_glb).with_suffix('.log')
    with log.open('w') as f:
        result = subprocess.run(cmd, cwd=Path(out_glb).parent, stdout=f, stderr=subprocess.STDOUT)
    if result.returncode:
        raise SystemExit(log.read_text(errors='replace')[-3500:]+'\nFalló el horneado NPC')
    log.unlink()
    info_path = Path(out_glb).with_suffix('.json')
    info = json.loads(info_path.read_text())
    info_path.unlink()
    return info


def patch(path, limits):
    """Joint limits as in the level and alpha MASK on every cut-out material.

    With another game's skeleton the limits are left out: they are written in the
    generator's bone names and rest axes."""
    if limits is not None:
        joints.patch_glb(path, limits)
    doc, chunks = joints.read_glb(path)
    for mat in doc.get('materials', []):
        if mat.get('alphaMode') == 'BLEND':
            mat['alphaMode'] = 'MASK'
            mat['alphaCutoff'] = .5
    joints.write_glb(path, doc, chunks)


def _accessor(doc, raw, offset, i):
    a = doc['accessors'][i]
    view = doc['bufferViews'][a['bufferView']]
    dt = np.dtype({5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}[a['componentType']])
    width = {'VEC2': 2, 'SCALAR': 1, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[a['type']]
    return np.ndarray((a['count'], width), dt, buffer=raw, offset=offset+a.get('byteOffset', 0)+view.get('byteOffset', 0),
                      strides=(view.get('byteStride', width*dt.itemsize), dt.itemsize))


def _load(path):
    raw = Path(path).read_bytes()
    n = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20+n])
    return doc, raw, 28+n


def _bind(doc, raw, offset):
    skin = doc['skins'][0]
    names = [doc['nodes'][j]['name'] for j in skin['joints']]
    rest = _accessor(doc, raw, offset, skin['inverseBindMatrices']).reshape(-1, 4, 4)
    return dict(zip(names, rest))


def verify(path, level_path, cap, level_report, rig=None):
    """Check the NPC against the level it was baked from, or against the skeleton preset."""
    doc, raw, offset = _load(path)

    def check(ok, msg):
        if not ok:
            raise ValueError(Path(path).name+' '+msg)
    check(not any('uri' in r for field in ('buffers', 'images') for r in doc.get(field, [])), 'recurso externo')
    check(len(doc.get('skins', [])) == 1, 'debe tener un solo esqueleto')
    level_doc, level_raw, level_offset = _load(level_path)
    mine, theirs = _bind(doc, raw, offset), _bind(level_doc, level_raw, level_offset)
    if rig:
        preset = json.loads(rig_preset(rig).read_text(encoding='utf8'))
        names = {n['name'] for n in doc['nodes']}
        optional = {'camara'} - set(mine)                 # solo con --camera
        check(set(mine) == set(preset['parents'])-optional, 'huesos distintos del esqueleto '+rig)
        parent = {c: i for i, n in enumerate(doc['nodes']) for c in n.get('children', [])}
        for i, node in enumerate(doc['nodes']):
            if node['name'] in preset['parents']:
                up = doc['nodes'][parent[i]]['name'] if i in parent else None
                check(up == (preset['parents'][node['name']] or preset['armature']), 'jerarquía distinta en '+node['name'])
        need = {'piel', 'ropa', 'zapatos'}
        check(need <= names, 'faltan mallas '+', '.join(sorted(need-names)))
        # Same skeleton, turned round: the bone lengths do not change.
        inv = {v: k for k, v in preset['bones'].items()}
        length = lambda bind: {k: float(np.linalg.norm(np.linalg.inv(m.T)[:3, 3])) for k, m in bind.items()}
        a, b = length(mine), length({preset['bones'][k]: v for k, v in theirs.items()})
        check(all(abs(a[k]-b[k]) < 1e-3 for k in a), 'reposo distinto del nivel')
        theirs = mine
    check(set(mine) == set(theirs), 'huesos distintos del nivel')
    check(rig or all(np.allclose(mine[k], theirs[k], atol=1e-4) for k in mine), 'reposo distinto del nivel')
    opaque, masked, total, lowest = [], [], 0, np.inf
    morphs = []
    for node in doc['nodes']:
        if 'mesh' not in node:
            continue
        check('skin' in node, 'malla sin vínculo '+node['name'])
        mesh = doc['meshes'][node['mesh']]
        morphs += mesh.get('extras', {}).get('targetNames', [])
        for p in mesh['primitives']:
            at = p['attributes']
            v = _accessor(doc, raw, offset, at['POSITION'])
            ix = _accessor(doc, raw, offset, p['indices'])
            w = _accessor(doc, raw, offset, at['WEIGHTS_0'])
            check(p.get('mode', 4) == 4 and len(ix) % 3 == 0 and ix.max() < len(v) and np.isfinite(v).all(), 'geometría')
            check('WEIGHTS_1' not in at and np.abs(w.sum(1)-1).max() < 1e-4 and w.min() >= 0, 'pesos')
            uv = _accessor(doc, raw, offset, at['TEXCOORD_0'])
            check(np.isfinite(uv).all() and uv.min() >= -1e-4 and uv.max() <= 1+1e-4, 'UV fuera del atlas')
            mat = doc['materials'][p['material']]
            pbr = mat.get('pbrMetallicRoughness', {})
            check('baseColorTexture' in pbr, 'material sin textura '+mat['name'])
            if mat.get('alphaMode') in (None, 'OPAQUE'):
                check('normalTexture' in mat and 'occlusionTexture' in mat and 'metallicRoughnessTexture' in pbr,
                      'faltan normales, oclusión o rugosidad')
                check('COLOR_0' not in at, 'el color va en la textura, no por vértice')
                opaque.append(mat['name'])
                lowest = min(lowest, float(v[:, 1].min()))
            else:
                check(mat['alphaMode'] == 'MASK' and mat.get('doubleSided'), 'recorte sin máscara alfa')
                masked.append(mat['name'])
            total += len(ix)//3
    check(len(set(opaque)) == 1, 'debe haber un solo material opaco')
    check(0 < total <= cap, 'presupuesto excedido '+str(total))
    check(abs(lowest) < .004, 'pie fuera del suelo')
    if level_report['face']['rig'] == 'basic':
        check(set(MORPHS) <= set(morphs), 'morfos faciales incompletos')
    clips = {a.get('name') for a in doc.get('animations', [])}
    check(clips == (set() if rig else {a.get('name') for a in level_doc.get('animations', [])}), 'clips distintos del nivel')
    sizes = set()
    for tex in (pbr_tex for m in doc['materials'] if m['name'] in opaque for pbr_tex in
                (m['pbrMetallicRoughness']['baseColorTexture'], m['normalTexture'], m['occlusionTexture'])):
        image = doc['images'][doc['textures'][tex['index']]['source']]
        view = doc['bufferViews'][image['bufferView']]
        data = raw[offset+view.get('byteOffset', 0):offset+view.get('byteOffset', 0)+view['byteLength']]
        sizes.add(_image_size(data))
    check(len(sizes) == 1, 'texturas de tamaños distintos')
    return dict(file=Path(path).name, rig=rig or 'generador', triangles=total, draw_calls=len(opaque)+len(masked),
                materials=sorted(set(opaque))+sorted(set(masked)), texture=next(iter(sizes))[0],
                bytes=len(raw), clips=sorted(c for c in clips if c))


def _image_size(data):
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        return struct.unpack_from('>II', data, 16)
    i = 2
    while i < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        kind = data[i+1]
        length = struct.unpack_from('>H', data, i+2)[0]
        if kind in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack_from('>HH', data, i+5)
            return w, h
        i += 2+length
    raise ValueError('Imagen sin tamaño legible')
