"""Kit de avatar: un personaje con un morfo por control, para que un juego lo ajuste sin Blender.

El generador construye las superficies en Python (geometry.surfaces) con la misma topología para cualquier valor de
los controles anatómicos: cada control mueve vértices pero no cambia la malla. Este módulo construye la receta base
y, para cada control, la receta con el control en su mínimo y en su máximo, y guarda la diferencia:

  morfos   "<control>.max" y "<control>.min": desplazamiento de cada vértice (unidades del generador) de cada pieza
           (sección|material) que se mueve. export.py los traslada a la malla reducida como shape keys, igual que
           los morfos faciales.
  huesos   para los mismos morfos, el desplazamiento de la cabeza y la cola de cada hueso (skeleton.py), para que
           el juego mueva el esqueleto junto con la malla.

En el juego, con el control en v (base b, mínimo lo, máximo hi): peso de "<control>.max" = (v-b)/(hi-b) si v > b,
peso de "<control>.min" = (b-v)/(b-lo) si v < b. Entre la base y cada extremo la forma es lineal (dos tramos).

Quedan fuera: la estatura (es una escala uniforme del personaje: estatura / design_height), el volumen de la barba
(cambia la cantidad de mechones: va como variante), la laxitud articular y las canas (no mueven la malla) y los
controles que con esta receta no mueven ningún vértice (por ejemplo, el párpado sin rig facial).
"""
import numpy as np

from controls import CONTROLS

APART = ('height', 'beard_volume', 'joint_laxity', 'hair_gray')
EPS = 1e-5          # unidades del generador (~cm): por debajo, el vértice no se mueve


def _build(recipe, limit):
    """Superficies {sección|material: vértices} y huesos {nombre: (cabeza, cola)} de una receta."""
    import geometry
    from skeleton import skeleton
    parts = {s + '|' + k: np.array(v, np.float32) for s, k, v, _ in geometry.surfaces(recipe, limit)}
    bones = {n: (np.array(h, float), np.array(t, float)) for n, (h, t, _) in skeleton(list(geometry.digits), recipe).items()}
    return parts, bones


def controls(recipe=None):
    """Controles que el kit convierte en morfos."""
    return [k for k, c in CONTROLS.items() if c.affects_mesh and k not in APART]


def compute(recipe, limit, keys=None, log=None):
    """Morfos y huesos del kit para la receta (los controles toman su valor por defecto como base)."""
    base = dict(recipe)
    for k in controls():
        base[k] = CONTROLS[k].default
    parts0, bones0 = _build(base, limit)
    morphs, bones, info = {}, {}, {}
    for k in keys or controls():
        c = CONTROLS[k]
        info[k] = dict(low=c.low, high=c.high, base=c.default, label=c.label, region=c.region, level=c.level, morphs=[])
        for end, value in (('max', c.high), ('min', c.low)):
            if abs(value - c.default) < 1e-9:
                continue
            parts, bns = _build({**base, k: value}, limit)
            if set(parts) != set(parts0) or any(parts[p].shape != parts0[p].shape for p in parts0):
                raise ValueError('El control %s cambia la topología: no puede ser un morfo' % k)
            name = k + '.' + end
            moved = {}
            for p, v0 in parts0.items():
                d = parts[p] - v0
                idx = np.flatnonzero(np.abs(d).max(1) > EPS)
                if len(idx):
                    moved[p] = (idx.astype(np.int32), d[idx].astype(np.float32))
            if not moved:
                continue
            morphs[name] = moved
            bones[name] = {n: ((bns[n][0] - h).tolist(), (bns[n][1] - t).tolist()) for n, (h, t) in bones0.items()
                           if np.abs(bns[n][0] - h).max() > EPS or np.abs(bns[n][1] - t).max() > EPS}
            info[k]['morphs'].append(name)
        if log:
            log(k, info[k]['morphs'])
    info = {k: v for k, v in info.items() if v['morphs']}
    return dict(base={k: base[k] for k in controls()}, controls=info, morphs=morphs, bones=bones)


def save(kit, path):
    """Morfos en un .npz (vértices de cada pieza) y el resto en el mismo archivo como JSON."""
    import json
    arrays = {}
    index = {}
    for name, parts in kit['morphs'].items():
        index[name] = []
        for p, (idx, d) in parts.items():
            j = len(arrays) // 2
            arrays['i%d' % j], arrays['d%d' % j] = idx, d
            index[name].append([p, j])
    meta = dict(base=kit['base'], controls=kit['controls'], bones=kit['bones'], index=index)
    np.savez_compressed(path, meta=np.frombuffer(json.dumps(meta).encode(), np.uint8), **arrays)


def load(path):
    import json
    z = np.load(path)
    meta = json.loads(bytes(z['meta']).decode())
    morphs = {name: {p: (z['i%d' % j], z['d%d' % j]) for p, j in parts} for name, parts in meta.pop('index').items()}
    return {**meta, 'morphs': morphs}


def to_game(d, s):
    """Vector de las unidades del generador a metros en ejes glTF/Godot del NPC con --rig sms2: el generador escala
    por s y refleja Y, el NPC gira 180 grados en Z y glTF pasa Z arriba a Y arriba."""
    dx, dy, dz = d
    return [round(-s * dx, 6), round(s * dz, 6), round(-s * dy, 6)]


def write_json(kit, recipe, skeleton, rig_path, path, exported):
    """Descripción del kit para el juego: controles con sus morfos, estatura y desplazamiento de los huesos."""
    import json
    from pathlib import Path
    from anatomy import design_height
    rig = json.loads(Path(rig_path).read_text())
    present = set(exported['morphs'])          # los morfos de piezas que este nivel no conserva no llegan al GLB
    controls = {}
    for k, c in kit['controls'].items():
        names = [m for m in c['morphs'] if m in present]
        if names:
            controls[k] = {**c, 'morphs': names}
    s = float(skeleton['scale'][0])
    h = CONTROLS['height']
    bones = {name: {rig['bones'][b]: [to_game(dh, s), to_game(dt, s)] for b, (dh, dt) in moved.items()}
             for name, moved in kit['bones'].items() if name in present}
    doc = dict(
        version=1,
        sex=recipe['sex'],
        units='metros, ejes de Godot (Y arriba), espacio del esqueleto',
        uso='peso de <control>.max = (v-base)/(max-base) si v > base; de <control>.min = (base-v)/(base-min) si v < base',
        height=dict(base=recipe['height'], low=h.low, high=h.high, label=h.label,
                    uso='escala uniforme del personaje: estatura / base', design_height=design_height(recipe)),
        controls=controls,
        bones=bones,
    )
    Path(path).write_text(json.dumps(doc, ensure_ascii=False, indent=1))
    return dict(controls=len(controls), morphs=sum(len(c['morphs']) for c in controls.values()),
                dropped=sorted(set(kit['morphs']) - present), pieces=len(exported['parts']), without=exported['missing'])
