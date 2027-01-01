"""Bake a game NPC from a generated level: one opaque skinned mesh with one material.

Run inside Blender on a level .blend written by export.py:
  blender -b Nivel.blend -P npc_bake.py -- salida.glb fuente.blend 1024 [render.png] [--rig esqueleto.json]

The colour, normals and roughness come from the source level (usually 100k) projected
onto the low mesh, so folds, seams and facial relief survive the decimation. Ambient
occlusion is baked on the low mesh itself. Alpha-tested parts (hair cards, accessory
atlas) keep their own textures and become one extra mesh each.

With --rig (presets/sms2_rig.json) the bones take the names, hierarchy and rest axes
of another game's skeleton and the body is split into the meshes that game looks up
by name (piel, ropa, zapatos, pelo), all sharing the one baked material.
"""
import bpy, sys, os, math, json, re
import numpy as np
from mathutils import Matrix, Vector

args = sys.argv[sys.argv.index('--')+1:]
RIG = None
if '--rig' in args:
    i = args.index('--rig')
    RIG = json.load(open(args[i+1], encoding='utf8'))
    del args[i:i+2]
OUT, SOURCE, SIZE = args[0], args[1], int(args[2])
PREVIEW = args[3] if len(args) > 3 else ''
PREVIEW_CLOSE = RIG and os.getenv('SMS2_CLOSE_PREVIEW') == '1'
HEAD = 3.15 if PREVIEW_CLOSE else 2.6
SAME = os.path.abspath(SOURCE) == os.path.abspath(bpy.data.filepath)

sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.frame_set(1)
arm = next(o for o in sc.objects if o.type == 'ARMATURE')
arm.data.pose_position = 'REST'
height = max(b.head_local.z for b in arm.data.bones)/.93


def principled(mat):
    return next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if mat and mat.use_nodes else None


def cutout(ob):
    for mat in ob.data.materials:
        bs = principled(mat)
        if bs and bs.inputs['Alpha'].is_linked:
            return mat
    return None


def parts(owner):
    return [o for o in sc.objects if o.type == 'MESH' and o.parent == owner]


low = parts(arm)
solid = [o for o in low if not cutout(o)]
cards = [o for o in low if cutout(o)]

# Source: a denser level of the same recipe (same rest pose and skeleton) or this one.
holder = bpy.data.collections.new('Fuente')
sc.collection.children.link(holder)
if SAME:
    high = []
    for o in solid:
        c = o.copy()
        c.data = o.data.copy()
        holder.objects.link(c)
        high.append(c)
else:
    with bpy.data.libraries.load(SOURCE, link=False) as (src, dst):
        dst.objects = list(src.objects)
    rig = next(o for o in dst.objects if o and o.type == 'ARMATURE')
    rig.data.pose_position = 'REST'
    high = []
    for o in dst.objects:
        if not o or o.type != 'MESH' or o.parent != rig:
            continue
        holder.objects.link(o)
        if cutout(o) or o.name.startswith('ACC/'):
            continue
        high.append(o)
    holder.objects.link(rig)
for o in high:
    m = o.matrix_world.copy()
    o.parent = None
    o.matrix_world = m
    for mod in list(o.modifiers):
        o.modifiers.remove(mod)
    if o.data.shape_keys:
        o.shape_key_clear()
for o in holder.objects:
    if o not in high:
        o.hide_render = True
        o.hide_viewport = True

# Textures of the original materials keep reading their own UV layer after joining.
for o in solid+high:
    if not o.data.uv_layers:
        continue
    name = o.data.uv_layers[0].name
    for mat in o.data.materials:
        tree = mat.node_tree
        for n in list(tree.nodes):
            if n.type == 'TEX_IMAGE' and not n.inputs['Vector'].is_linked:
                uv = tree.nodes.new('ShaderNodeUVMap')
                uv.uv_map = name
                tree.links.new(uv.outputs['UV'], n.inputs['Vector'])
for o in solid:
    o.data.uv_layers.new(name='NPC')
    o.data.uv_layers.active = o.data.uv_layers['NPC']


def select(objs, active):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = active


def key(o):
    """(section, material) from 'section · material', without Blender's .001 suffix."""
    name = re.sub(r'\.\d{3}$', '', o.name)
    head, _, tail = name.partition(' · ')
    return head, tail


# Each low piece is projected only from its own piece in the source, plus the source
# details that this level dropped (seams, stitches, nail rims). A shirt edge never picks
# up the tee beneath it and an eyelid never picks up the white of the eye.
pieces = solid
kept = {key(o) for o in pieces}
sources = {}
for o in high:
    s, k = key(o)
    if (s, k) in kept:
        sources.setdefault((s, k), []).append(o)
for o in high:
    s, k = key(o)
    if (s, k) in kept:
        continue
    owner = [(a, b) for a, b in kept if a == s]
    # Dropped details go onto the largest piece of the same region.
    if owner:
        main = max(owner, key=lambda ab: sum(len(x.data.polygons) for x in pieces if key(x) == ab))
        sources.setdefault(main, []).append(o)


# One unwrap for the whole character. The head gets more texels: at crowd distance
# the face and hair are what tells two passengers apart.
face = next((o for o in pieces if key(o) == ('01 Rostro', 'Piel')), pieces[0])
select(pieces, face)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.003, area_weight=0, correct_aspect=True, scale_to_bounds=False)
bpy.ops.object.mode_set(mode='OBJECT')


def islands(mesh, layer):
    """Faces joined by edges whose UVs coincide on both sides."""
    uv = np.empty(len(mesh.loops)*2, np.float32)
    layer.data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2)
    parent = list(range(len(mesh.polygons)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    seen = {}
    for p in mesh.polygons:
        loops = list(p.loop_indices)
        for a, b in zip(loops, loops[1:]+loops[:1]):
            va, vb = mesh.loops[a].vertex_index, mesh.loops[b].vertex_index
            key = (min(va, vb), max(va, vb))
            ua, ub = (uv[a], uv[b]) if va < vb else (uv[b], uv[a])
            sig = (round(float(ua[0]), 5), round(float(ua[1]), 5), round(float(ub[0]), 5), round(float(ub[1]), 5))
            other = seen.get(key)
            if other is None:
                seen[key] = (p.index, sig)
            elif other[1] == sig:
                parent[find(p.index)] = find(other[0])
    return np.array([find(i) for i in range(len(parent))]), uv


neck = next(b.head_local for b in arm.data.bones if b.name == 'Neck')
for ob in pieces:
    mesh = ob.data
    # La cámara también: sus islas son chicas y con pocos texeles tomaban el color de la ropa vecina.
    camera = key(ob)[0].startswith('ACC/camera/')
    group, uv = islands(mesh, mesh.uv_layers['NPC'])
    co = np.empty(len(mesh.vertices)*3, np.float32)
    mesh.vertices.foreach_get('co', co)
    co = (np.array(ob.matrix_world)[:3, :3]@co.reshape(-1, 3).T).T+np.array(ob.matrix_world)[:3, 3]
    centre = np.array([co[list(p.vertices)].mean(0) for p in mesh.polygons])
    loop_face = np.empty(len(mesh.loops), int)
    for p in mesh.polygons:
        loop_face[list(p.loop_indices)] = p.index
    for g in np.unique(group):
        faces = group == g
        z = centre[faces, 2].mean()
        gain = HEAD if z > neck.z-.01 or camera else ((1.85 if PREVIEW_CLOSE else 1.25) if np.abs(centre[faces, 0]).mean() > .3*height/1.75 and z < neck.z-.25 else 1)
        if gain == 1:
            continue
        loops = np.flatnonzero(faces[loop_face])
        mid = uv[loops].mean(0)
        uv[loops] = mid+(uv[loops]-mid)*gain
    mesh.uv_layers['NPC'].data.foreach_set('uv', uv.ravel())
select(pieces, face)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.select_all(action='SELECT')
bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=2.5/SIZE, shape_method='CONCAVE')
bpy.ops.object.mode_set(mode='OBJECT')


def coverage():
    area = 0
    for ob in pieces:
        layer = ob.data.uv_layers['NPC'].data
        for p in ob.data.polygons:
            pts = [layer[i].uv for i in p.loop_indices]
            area += .5*abs(sum(a.x*b.y-b.x*a.y for a, b in zip(pts, pts[1:]+pts[:1])))
    return round(area, 3)


# Static portrait eyes occupy two small rectangles on the existing atlas.
eye_panel = next((ob for ob in pieces if 'npc_eye_rgb' in ob), None)
if eye_panel is not None:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import npc_eyes
    strip, _, _, eye_uv = npc_eyes.layout(SIZE)
    for ob in pieces:
        layer = ob.data.uv_layers['NPC'].data
        if ob == eye_panel:
            for loop in ob.data.loops:
                layer[loop.index].uv = eye_uv[loop.vertex_index]
        elif SIZE <= 1024 and os.path.exists('portrait.npz') and key(ob)[1] in ('Labio','Bermellón'):
            # Small smart-projected islands can be narrower than a texel.
            import mh_mouth
            lip_uv = mh_mouth.compact_uv(SIZE, strip, key(ob)[1]=='Labio')
            for loop in ob.data.loops:
                layer[loop.index].uv = lip_uv[loop.vertex_index]
        else:
            for item in layer:
                item.uv.y *= 1-(strip+4)/SIZE

USED = coverage()


# Head and neck skin are two closed meshes that cross at the nape (and under the jaw), the skull at some 45
# degrees to the neck. Each side kept its own normals, the occlusion of the crossing went into the colour and the
# projected normals redrew the corner: from behind the nape showed a hard line with a pale band above it. Near the
# crossing the normals of both sides turn to their average, so the shading runs on across it, and the normal map and
# the occlusion of the other side stays out (the occlusion is baked again for each, without the other).
SEAM = .025*height/1.75
seam = {}


def blend_seam(a, b):
    from mathutils.bvhtree import BVHTree
    from mathutils.interpolate import poly_3d_calc

    def world(ob):
        m = ob.matrix_world
        n3 = m.to_3x3().inverted().transposed()
        return [m @ v.co for v in ob.data.vertices], [(n3 @ v.normal).normalized() for v in ob.data.vertices]
    (ca, na), (cb, nb) = world(a), world(b)
    # Only the part of b outside a meets it at the crossing: the top of the neck tube inside the skull lies a
    # couple of centimetres under the cheeks and must not touch them.
    inside = BVHTree.FromPolygons(ca, [tuple(p.vertices) for p in a.data.polygons])
    out_b = []
    for q in cb:
        loc, normal, _, _ = inside.find_nearest(q)
        out_b.append(loc is None or (q-loc).dot(normal) > 0)
    faces = [p for p in b.data.polygons if any(out_b[j] for j in p.vertices)]
    if not faces:
        return np.zeros(len(ca)), na
    tree = BVHTree.FromPolygons(cb, [tuple(p.vertices) for p in faces])
    w = np.zeros(len(ca))
    out = []
    for i, (p, n) in enumerate(zip(ca, na)):
        hit = tree.find_nearest(p, SEAM)
        if hit[0] is None:
            out.append(n)
            continue
        poly = faces[hit[2]].vertices
        f = poly_3d_calc([cb[j] for j in poly], hit[0])
        other = sum((nb[j]*x for j, x in zip(poly, f)), Vector()).normalized()
        w[i] = 1-(hit[3]/SEAM)**2
        mid = (n+other).normalized() if (n+other).length > 1e-6 else n
        out.append(n.lerp(mid, w[i]).normalized())
    return w, out


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import elbow_seams


def elbow_pairs(objs):
    return elbow_seams.pairs({key(ob): ob for ob in objs})


def mark_seam(objs):
    """Weight of the crossing on the head and neck skin of objs, as the vertex attribute 'costura' (read by the
    colour bake). Returns {piece: (weights, blended normals)}."""
    head = [o for o in objs if key(o) == ('01 Rostro', 'Piel')]
    neck = [o for o in objs if key(o) == ('04 Cuello', 'Piel')]
    if len(head) != 1 or len(neck) != 1:
        return {}
    # Both sides are measured before either one changes.
    done = {ob: blend_seam(ob, other) for ob, other in ((head[0], neck[0]), (neck[0], head[0]))}
    for upper, lower in elbow_pairs(objs):
        done[upper] = blend_seam(upper, lower)
        done[lower] = blend_seam(lower, upper)
    print('costuras:', {ob.name: int((w > 0).sum()) for ob, (w, _) in done.items()})
    for ob, (w, _) in done.items():
        attr = ob.data.attributes.get('costura') or ob.data.attributes.new('costura', 'FLOAT', 'POINT')
        attr.data.foreach_set('value', w.astype(np.float32))
    return done


def smooth_crossing(surfaces):
    # Use one normal field on both sides of the crossing. The vertex
    # densities differ, so give each surface equal influence at the seam.
    from mathutils.kdtree import KDTree
    trees = []
    for ob, (weight, normals) in surfaces.items():
        if key(ob)[0] not in ('01 Rostro', '04 Cuello'):
            continue
        tree = KDTree(len(normals))
        for i, v in enumerate(ob.data.vertices):
            tree.insert(ob.matrix_world @ v.co, i)
        tree.balance()
        trees.append((tree, normals[:]))
    radius = .009*height
    for ob, (weight, normals) in surfaces.items():
        if key(ob)[0] not in ('01 Rostro', '04 Cuello'):
            continue
        for i in np.flatnonzero(weight):
            point = ob.matrix_world @ ob.data.vertices[int(i)].co
            field = Vector()
            for tree, ns in trees:
                local = Vector()
                for _, j, dist in tree.find_range(point, radius):
                    local += ns[j]*(1-(dist/radius)**2)**2
                field += local.normalized()
            if field.length > 1.1 and field.dot(normals[i]) > 0:
                normals[i] = normals[i].lerp(field.normalized(), .8*weight[i]).normalized()


crossings = mark_seam(pieces)
if os.path.exists('portrait.npz'):
    smooth_crossing(crossings)
for ob, (w, normals) in crossings.items():
    if os.path.exists('portrait.npz') and key(ob)[0] in ('01 Rostro', '04 Cuello'):
        # Average across geometric neighbours before UV splitting. Limit
        # diffusion to the jaw/neck and avoid crossing folded surfaces.
        rings = [[] for _ in normals]
        for edge in ob.data.edges:
            a, b = edge.vertices
            if normals[a].dot(normals[b]) > .53:
                rings[a].append(normals[b])
                rings[b].append(normals[a])
        for i, ring in enumerate(rings):
            if ring and (key(ob)[0]=='04 Cuello' or ob.data.vertices[i].co.z < .89*height):
                normals[i] = normals[i].lerp(sum(ring, Vector())/len(ring), .46).normalized()
    inv = ob.matrix_world.to_3x3().transposed()
    ob.data.normals_split_custom_set_from_vertices([(inv @ n).normalized() for n in normals])
    seam[ob.name] = w
mark_seam(high)

if os.path.exists('portrait.npz') and eye_panel is not None:
    # Preserve separate UVs and the closing edge. Roll outer normals
    # into the underlying cheek instead of lighting two isolated strips.
    import mh_mouth
    t, f = mh_mouth.parameters()
    fade = np.maximum(f**2, np.abs(t)**4).ravel()
    for lip in pieces:
        if key(lip)[1] not in ('Labio', 'Bermellón'):
            continue
        ns = []
        for i, v in enumerate(lip.data.vertices):
            ok, _, n, _ = face.closest_point_on_mesh(v.co)
            ns.append(v.normal.lerp(n, .92*fade[i]).normalized() if ok else v.normal)
        lip.data.normals_split_custom_set_from_vertices(ns)


def seam_faces(ob):
    """1 away from the head-neck crossing, down to 0 on it."""
    w = seam.get(ob.name)
    if w is None:
        return 1
    return np.array([1-np.mean([w[j] for j in p.vertices]) for p in ob.data.polygons])


def pixels(img):
    a = np.empty(SIZE*SIZE*4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(-1, 4)


def image(name, colour, data):
    img = bpy.data.images.new(name, SIZE, SIZE, alpha=False)
    img.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    img.generated_color = colour
    return img


def target(img):
    for mat in {m for o in pieces for m in o.data.materials}:
        tree = mat.node_tree
        node = tree.nodes.get('NPC destino') or tree.nodes.new('ShaderNodeTexImage')
        node.name = 'NPC destino'
        node.image = img
        tree.nodes.active = node


bake = sc.render.bake
bake.margin = 2
bake.margin_type = 'EXTEND'
bake.max_ray_distance = .06
bake.cage_extrusion = .02
sc.cycles.samples = 1


def run(kind, projected=False, skip=()):
    bake.use_clear = False
    if not projected:
        select([o for o in pieces if o not in skip], face)
        bake.use_selected_to_active = False
        bpy.ops.object.bake(type=kind, use_clear=False)
        return
    bake.use_selected_to_active = True
    for ob in pieces:
        match = sources.get(key(ob))
        if not match:
            continue
        select(match+[ob], ob)
        bpy.ops.object.bake(type=kind, use_clear=False)


rough = image('NPC rugosidad', (.7, .7, .7, 1), True)
target(rough)
run('ROUGHNESS')

# Flat albedo reads as plasticine. Add what a texture artist would paint by hand:
# grime in the creases, worn ridges, a slow mottle and a fine fibre grain on cloth.
SKIN = ('Piel', 'Rostro', 'Labio', 'Bermellón', 'Pómulo', 'Uñas', 'Comisuras')
HAIR = ('Cabello', 'Mechones', 'Castaño', 'Barba', 'Bigote', 'Vello', 'Puntas')
SHINY = ('Esclerótica', 'Avellana', 'Limbo', 'Miel', 'Pupila', 'Menisco', 'Reflejo', 'Móvil', 'Acero', 'Esfera', 'Vidrio', 'Corozo', 'Montura')


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from textile_finish import gloss_limit, is_fabric


def emission(mat):
    tree = mat.node_tree
    if tree.get('npc_emission'):
        return
    tree['npc_emission'] = True
    nodes, link = tree.nodes, tree.links.new
    out = next((n for n in nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None) or nodes.new('ShaderNodeOutputMaterial')
    bs = principled(mat)
    em = nodes.new('ShaderNodeEmission')
    base = bs.inputs['Base Color'] if bs else None
    rgb = nodes.new('ShaderNodeRGB')
    rgb.outputs[0].default_value = tuple(base.default_value) if base else (.5, .5, .5, 1)
    source = base.links[0].from_socket if base is not None and base.is_linked else rgb.outputs[0]
    name = mat.name
    shiny = any(k in name for k in SHINY)
    skin = any(k in name for k in SKIN)
    hair = any(k in name for k in HAIR)
    textile = RIG and is_fabric(name)
    colour = source
    if not shiny:
        geo = nodes.new('ShaderNodeNewGeometry')
        coords = nodes.new('ShaderNodeTexCoord')
        # Pointiness of the dense source: concave < .5 < convex.
        curve = nodes.new('ShaderNodeMapRange')
        curve.inputs['From Min'].default_value = .44
        curve.inputs['From Max'].default_value = .56
        amount = .31 if textile else .06 if skin else (.1 if hair else .15)
        curve.inputs['To Min'].default_value = 1-amount
        curve.inputs['To Max'].default_value = 1+amount*.55
        link(geo.outputs['Pointiness'], curve.inputs['Value'])
        if skin or any(k in name for k in ("Algodón", "Sarga")):
            # The rim where the skull meets the neck is no ridge of the skin (see mark_seam): no curvature there.
            seam_at = nodes.new('ShaderNodeAttribute')
            seam_at.attribute_name = 'costura'
            flat = nodes.new('ShaderNodeMix')
            flat.data_type = 'FLOAT'
            link(seam_at.outputs['Fac'], flat.inputs['Factor'])
            link(curve.outputs[0], flat.inputs['A'])
            flat.inputs['B'].default_value = 1
            curve = flat
        mottle = nodes.new('ShaderNodeTexNoise')
        mottle.inputs['Scale'].default_value = 7 if skin else 11
        mottle.inputs['Detail'].default_value = 5
        link(coords.outputs['Object'], mottle.inputs['Vector'])
        slow = nodes.new('ShaderNodeMapRange')
        spread = .19 if textile else .025 if skin else .07
        slow.inputs['To Min'].default_value = 1-spread
        slow.inputs['To Max'].default_value = 1+spread
        link(mottle.outputs['Fac'], slow.inputs['Value'])
        grain = nodes.new('ShaderNodeTexNoise')
        grain.inputs['Scale'].default_value = 260 if hair else 140
        grain.inputs['Detail'].default_value = 2
        # Brushed fibres in object space continue across UV islands.
        fibre = coords.outputs['Object']
        if textile:
            stretch = nodes.new('ShaderNodeVectorMath')
            stretch.operation = 'MULTIPLY'
            stretch.inputs[1].default_value = (.9, .9, .32)
            link(fibre, stretch.inputs[0])
            fibre = stretch.outputs[0]
        link(fibre, grain.inputs['Vector'])
        fine = nodes.new('ShaderNodeMapRange')
        spread = .32 if textile else 0 if skin else .07
        fine.inputs['To Min'].default_value = 1-spread
        fine.inputs['To Max'].default_value = 1+spread
        link(grain.outputs['Fac'], fine.inputs['Value'])
        product = None
        for factor in (curve, slow, fine):
            m = nodes.new('ShaderNodeVectorMath')
            m.operation = 'MULTIPLY'
            link(colour, m.inputs[0])
            link(factor.outputs[0], m.inputs[1])
            colour = m.outputs[0]
    link(colour, em.inputs['Color'])
    link(em.outputs[0], out.inputs['Surface'])
    if out.inputs['Displacement'].is_linked:
        tree.links.remove(out.inputs['Displacement'].links[0])


for o in pieces+high:
    for mat in o.data.materials:
        emission(mat)
# Projected texels where the source has no surface nearby keep a sentinel colour and
# are filled from the low mesh's own material afterwards.
MISS = (1, 0, 1, 1)
own = image('NPC color propio', (.5, .5, .5, 1), False)
target(own)
run('EMIT')
colour = image('NPC color', MISS, False)
target(colour)
run('EMIT', True)
# La cámara no tiene detalle fino que proyectar y sus piezas finas fallan los rayos: toma el color de su propio
# material (si no, el relleno de los fallos crecía desde la ropa vecina).
cams = [o for o in pieces if key(o)[0].startswith('ACC/camera/')]
if cams:
    run('EMIT', skip=[o for o in pieces if o not in cams])


def fill(img, sentinel, other, grow=24):
    """Grow projected texels into the ones the source missed, then fall back to other."""
    a = pixels(img).reshape(SIZE, SIZE, 4)
    miss = (np.abs(a[..., :3]-np.array(sentinel[:3])) < .02).all(-1)
    share = float(miss.mean())
    for _ in range(grow):
        if not miss.any():
            break
        total = np.zeros_like(a)
        count = np.zeros((SIZE, SIZE, 1), np.float32)
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            ok = np.roll(~miss, step, axis)
            total += np.roll(a, step, axis)*ok[..., None]
            count += ok[..., None]
        grow_now = miss & (count[..., 0] > 0)
        a[grow_now] = total[grow_now]/count[grow_now]
        miss &= ~grow_now
    a = a.reshape(-1, 4)
    flat = miss.ravel()
    a[flat] = other[flat] if np.ndim(other) == 2 else other
    img.pixels.foreach_set(a.ravel())
    return share


normal = image('NPC normal', (0, 0, 0, 1), True)
target(normal)
run('NORMAL', True)

# Occlusion of the low mesh alone, short range, without the source or the studio.
for o in sc.objects:
    if o not in pieces and o.type == 'MESH':
        o.hide_render = True
for o in cards:
    o.hide_render = False
# Thin glasses frames would print their outline on the cheeks: the engine shades them live.
frames = [o for o in pieces if key(o)[1] == 'Montura']
for o in frames:
    o.hide_render = True
sc.world.light_settings.distance = .11*height/1.75
sc.cycles.samples = 48
occlusion = image('NPC oclusión', (1, 1, 1, 1), True)
target(occlusion)
run('AO', skip=frames)
# Head and neck must not shade each other where they cross (see mark_seam): the occlusion of each one is baked again
# with the other one hidden. Hair, collar and the rest still shade them.
# Keep all unrelated occluders, including the cuff and any accessories.
pairs = list(elbow_pairs(pieces))
neck_pair = [o for o in pieces if o.name in seam and key(o)[0][:2] in ('01', '04')]
if len(neck_pair) == 2:
    pairs.append(neck_pair)
for pair in pairs:
    bake.use_selected_to_active = False
    for ob in pair:
        for o in pair:
            o.hide_render = o is not ob
        select([ob], ob)
        bpy.ops.object.bake(type='AO', use_clear=False)
    for o in pair:
        o.hide_render = False
sc.cycles.samples = 1


MISSED = dict(color=round(fill(colour, MISS, pixels(own)), 4), normal=round(fill(normal, (0, 0, 0), np.array([.5, .5, 1, 1])), 4))
# Thin hair locks sit a few millimetres over the scalp and eyes over the lids: full
# occlusion would paint them black. Weight it per material.
def mask(rule):
    """Per-texel weight of each low piece, rasterised in UV space.

    rule(piece) returns one weight for the piece or an array with one per face."""
    out = np.ones((SIZE, SIZE), np.float32)
    for ob in pieces:
        w = rule(ob)
        if np.ndim(w) == 0 and w == 1:
            continue
        faces = np.broadcast_to(np.asarray(w, np.float32), (len(ob.data.polygons),))
        layer = ob.data.uv_layers['NPC'].data
        for p in ob.data.polygons:
            w = float(faces[p.index])
            if w >= 1:
                continue
            pts = np.array([layer[i].uv for i in p.loop_indices])*SIZE-.5
            for i in range(1, len(pts)-1):
                tri = pts[[0, i, i+1]]
                x0, y0 = np.maximum(np.floor(tri.min(0)).astype(int)-2, 0)
                x1, y1 = np.minimum(np.ceil(tri.max(0)).astype(int)+2, SIZE-1)
                if x1 < x0 or y1 < y0:
                    continue
                gx, gy = np.meshgrid(np.arange(x0, x1+1), np.arange(y0, y1+1))
                (ax, ay), (bx, by), (cx, cy) = tri
                det = (by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
                if abs(det) < 1e-12:
                    continue
                l1 = ((by-cy)*(gx-cx)+(cx-bx)*(gy-cy))/det
                l2 = ((cy-ay)*(gx-cx)+(ax-cx)*(gy-cy))/det
                inside = (l1 > -.3) & (l2 > -.3) & (1-l1-l2 > -.3)
                block = out[y0:y1+1, x0:x1+1]
                block[inside] = np.minimum(block[inside], w)
    return out.ravel()


def shiny(name):
    return any(k in name for k in SHINY)


def hairy(name):
    return any(k in name for k in HAIR)


def centres(ob):
    co = np.empty(len(ob.data.vertices)*3, np.float32)
    ob.data.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    m = np.array(ob.matrix_world)
    co = co@m[:3, :3].T+m[:3, 3]
    return np.array([co[list(p.vertices)].mean(0) for p in ob.data.polygons])


# Around the eyes the decimated lids lie over the hole the dense source leaves for the
# eyeball: rays miss or land on the inner lid and draw a pale ring. There the low mesh's
# own material, the same pigment maps without the projection, reads better.
irises = [o for o in pieces if key(o)[1] == 'Avellana']
eyes = []
if irises:
    pts = np.concatenate([centres(o) for o in irises])
    eyes = [pts[pts[:, 0] < 0].mean(0), pts[pts[:, 0] >= 0].mean(0)] if (pts[:, 0] < 0).any() and (pts[:, 0] >= 0).any() else []


def around_eyes(ob):
    if not eyes or key(ob) != ('01 Rostro', 'Piel'):
        return 1
    span = float(np.linalg.norm(eyes[0]-eyes[1]))
    c = centres(ob)
    d = np.min([np.linalg.norm((c-e)*np.array([.8, 1, 1.35]), axis=1) for e in eyes], axis=0)/span
    if eye_panel is not None:
        return np.clip((d-.40)/.16, 0, 1)
    return np.clip((d-.3)/.17, 0, 1)


lids = mask(around_eyes)
contact = lids
if eye_panel is not None:
    # Retain some relief without projecting the high LOD's separate lips and lid rims.
    face_weight = mask(lambda ob: .22 if key(ob) == ('01 Rostro', 'Piel') else
                       0 if key(ob)[1] in ('Labio','Bermellón','Comisuras') else 1)
    contact = np.minimum(lids, face_weight)
    if os.path.exists('portrait.npz'):
        # Keep the collar and hair's own AO even where the dense source
        # would project irregular ear tubes and seams onto the neck.
        face_weight = np.minimum(face_weight, mask(lambda ob: .12 if key(ob) in
            (('01 Rostro','Pómulo'), ('04 Cuello','Piel')) else 1))
    lids = np.minimum(lids, face_weight)
blend = pixels(colour)
blend[:, :3] = blend[:, :3]*lids[:, None]+pixels(own)[:, :3]*(1-lids[:, None])
colour.pixels.foreach_set(blend.ravel())
# The lid ring tucks under the face skin: that seam is not a crease to darken.
weight = np.minimum(mask(lambda o: 0 if shiny(key(o)[1]) else (.3 if hairy(key(o)[1]) else 1)), contact)
# Hair locks are thin two-sided strips: the projection can land on their back face and
# invert the normal. Their shading comes from the hair cards, not from a normal map.
relief = np.minimum(np.minimum(mask(lambda o: 0 if shiny(key(o)[1]) or hairy(key(o)[1]) else 1), lids), mask(seam_faces))
flat_normal = pixels(normal)
flat_normal[:, :3] = flat_normal[:, :3]*relief[:, None]+np.array([.5, .5, 1])*(1-relief[:, None])
skin_roughness = np.clip(pixels(rough)[:, 0], .3, 1)
ao = np.clip(pixels(occlusion)[:, 0], 0, 1)
ao = 1-(1-ao)*weight
albedo = pixels(colour)
albedo[:, :3] *= (.5+.5*ao)[:, None]
albedo[:, :3] = np.clip(albedo[:, :3], 0, 1)
if eye_panel is not None:
    def positions(obj):
        return np.array([obj.matrix_world @ v.co for v in obj.data.vertices])
    mesh = face.data
    mesh.calc_loop_triangles()
    loop_xyz = positions(face)[[loop.vertex_index for loop in mesh.loops]]
    loop_uv = np.array([item.uv for item in mesh.uv_layers['NPC'].data])
    triangles = np.array([tuple(t.loops) for t in mesh.loop_triangles])
    if 'npc_skin_rgb' in eye_panel:
        import npc_skin
        covered = npc_skin.finish(SIZE, loop_xyz, loop_uv, triangles, positions(eye_panel),
                        albedo, flat_normal, skin_roughness, eye_panel['npc_skin_rgb'],
                        int(eye_panel['npc_skin_seed']))
    if os.path.exists('portrait.npz'):
        import mh_bake
        with np.load('portrait.npz') as pack:
            covered = mh_bake.finish(pack, SIZE, pieces, key, face, positions(eye_panel),
                                     albedo, skin_roughness, flat_normal, ao)
    npc_eyes.shade_skin(albedo.reshape(SIZE, SIZE, 4), loop_xyz, loop_uv,
                        triangles, positions(eye_panel))
    if 'npc_skin_rgb' in eye_panel:
        npc_skin.extend(SIZE, covered, albedo, flat_normal, skin_roughness)
    npc_eyes.paint(albedo, SIZE, (eye_panel['npc_eye_rgb'], eye_panel['npc_iris'], eye_panel['npc_pupil']))
    # The strip is outside all other UVs. Keep the cornea clear of
    # projection noise and use its actual curvature for the specular lobe.
    h, w, _, _ = npc_eyes.layout(SIZE)
    eye_area = np.s_[-h:, :2*w]
    skin_roughness.reshape(SIZE,SIZE)[eye_area] = .265
    flat_normal.reshape(SIZE,SIZE,4)[eye_area][:,:,:3] = [.5,.5,1]

from hand_atlas import hand_texels

if RIG:
    for ob in pieces:
        region, pigment = key(ob)
        if not region.startswith('10 Antebrazos') or pigment != 'Piel':
            continue
        mesh = ob.data
        mesh.calc_loop_triangles()
        uv = np.array([t.uv[:] for t in mesh.uv_layers['NPC'].data])
        area = hand_texels(SIZE, uv[[t.loops[:] for t in mesh.loop_triangles]])
        # Keep the hand's own pigment even when a projection misses between
        # fingers. Avoid importing opposing normals from the adjacent pad.
        base = np.median(pixels(own)[area, :3], axis=0)
        albedo[area, :3] = np.clip(albedo[area, :3], .68*base, 1.28*base)
        flat_normal[area, :3] = .18*flat_normal[area, :3]+.82*np.array([.5, .5, 1])
        ao[area] = np.maximum(.72, ao[area])
        skin_roughness[area] = np.clip(skin_roughness[area], .5, .85)
normal.pixels.foreach_set(flat_normal.ravel())
colour.pixels.foreach_set(albedo.ravel())
orm = np.ones_like(albedo)
orm[:, 0] = .25+.75*ao
orm[:, 1] = skin_roughness
if RIG:
    # Keep skin highlights broad and give woven surfaces a matte response.
    matte = 1-mask(lambda o: .57 if o == face and eye_panel is not None else gloss_limit(key(o)[1]))
    orm[:, 1] = np.maximum(orm[:, 1], matte)
orm[:, 2] = 0
packed = image('NPC orm', (1, 1, 0, 1), True)
packed.pixels.foreach_set(orm.ravel())
# Colour and normals compress well as JPEG. Occlusion and roughness share one image:
# chroma subsampling would mix them, so it stays PNG.
import tempfile
spool = tempfile.mkdtemp()


def stored(img, kind):
    path = os.path.join(spool, img.name.replace(' ', '_')+('.jpg' if kind == 'JPEG' else '.png'))
    img.filepath_raw = path
    img.file_format = kind
    img.save(quality=90)
    new = bpy.data.images.load(path)
    new.colorspace_settings.name = img.colorspace_settings.name
    new.name = img.name
    new.pack()
    return new


colour, normal, packed = stored(colour, 'JPEG'), stored(normal, 'JPEG'), stored(packed, 'PNG')

# The single material of the body.
mat = bpy.data.materials.new('NPC · cuerpo')
mat.use_nodes = True
tree = mat.node_tree
nodes, link = tree.nodes, tree.links.new
bs = principled(mat)
bs.inputs['Specular IOR Level'].default_value = .38
tc = nodes.new('ShaderNodeTexImage')
tc.image = colour
link(tc.outputs['Color'], bs.inputs['Base Color'])
tn = nodes.new('ShaderNodeTexImage')
tn.image = normal
nm = nodes.new('ShaderNodeNormalMap')
nm.uv_map = 'NPC'
link(tn.outputs['Color'], nm.inputs['Color'])
link(nm.outputs['Normal'], bs.inputs['Normal'])
to = nodes.new('ShaderNodeTexImage')
to.image = packed
sep = nodes.new('ShaderNodeSeparateColor')
link(to.outputs['Color'], sep.inputs['Color'])
link(sep.outputs['Green'], bs.inputs['Roughness'])
group = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
group.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
settings = nodes.new('ShaderNodeGroup')
settings.node_tree = group
link(sep.outputs['Red'], settings.inputs['Occlusion'])


def tidy(ob):
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    for layer in [l for l in ob.data.uv_layers if l.name != 'NPC']:
        ob.data.uv_layers.remove(layer)
    for attr in list(ob.data.color_attributes):
        ob.data.color_attributes.remove(attr)


# One mesh, or with --rig one mesh per name the game looks up. Same material for all.
groups = {}
for o in pieces:
    region = key(o)[0][:2]
    name = next((m for m, regions in RIG['meshes'].items() if region in regions), 'ropa') if RIG else 'NPC · cuerpo'
    groups.setdefault(name, []).append(o)
def same_keys(objs):
    """Blender's join keeps only the shape keys of the active mesh: give every piece the same set first (a piece
    that a morph does not move keeps its rest shape in it)."""
    names = []
    for o in objs:
        for kb in (o.data.shape_keys.key_blocks if o.data.shape_keys else ()):
            if kb.name not in names:
                names.append(kb.name)
    if not names:
        return
    for o in objs:
        if not o.data.shape_keys:
            o.shape_key_add(name=names[0], from_mix=False)
        have = {kb.name for kb in o.data.shape_keys.key_blocks}
        for n in names:
            if n not in have:
                o.shape_key_add(name=n, from_mix=False).value = 0


if eye_panel is not None and os.path.exists('portrait.npz'):
    eye_panel.shape_key_add(name="Basis", from_mix=False)
    coords = np.array([v.co[:] for v in eye_panel.data.vertices])
    for name, target in npc_eyes.poses(coords):
        shape = eye_panel.shape_key_add(name=name, from_mix=False)
        shape.data.foreach_set("co", target.astype(np.float32).ravel())
    for ob in cards:
        if key(ob) != ('01 Rostro', 'Cejas'):
            continue
        uv = np.zeros((len(ob.data.vertices), 2))
        for loop in ob.data.loops:
            uv[loop.vertex_index] = ob.data.uv_layers.active.data[loop.index].uv
        target = npc_eyes.closed_lashes(np.array([v.co[:] for v in ob.data.vertices]), uv, coords)
        ob.shape_key_add(name="Basis", from_mix=False)
        shape = ob.shape_key_add(name="blink", from_mix=False)
        shape.data.foreach_set("co", target.astype(np.float32).ravel())

bodies = []
for name, objs in groups.items():
    same_keys(objs)
    select(objs, objs[0])
    if len(objs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = ob.data.name = name
    tidy(ob)
    bodies.append(ob)

# Alpha-tested parts: one mesh per material.
masked = {}
for o in cards:
    masked.setdefault(cutout(o).name, []).append(o)
extra = []
for name, objs in masked.items():
    same_keys(objs)
    select(objs, objs[0])
    if len(objs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    if RIG:
        ob.name = ob.data.name = 'cejas' if 'Vello' in name else 'accesorios'
    else:
        ob.name = ob.data.name = 'NPC · '+('vello' if 'Vello' in name else 'recortes')
    extra.append(ob)

bpy.data.collections.remove(holder)
for o in list(bpy.data.objects):
    if o.type == 'MESH' and o.users == 0:
        bpy.data.objects.remove(o)
arm.data.pose_position = 'POSE'
if PREVIEW:
    sc.frame_set(1)
    sc.cycles.samples = 24
    # Some Blender builds ship Cycles without the CPU denoiser.
    import _cycles
    sc.cycles.use_denoising = bool(getattr(_cycles, "with_openimagedenoise", False))
    for o in sc.objects:
        if o.type == 'MESH':
            o.hide_render = o not in bodies+extra and not o.name.startswith('Fondo')
    sc.render.filepath = os.path.abspath(PREVIEW)
    bpy.ops.render.render(write_still=True)
if RIG:
    # The other skeleton faces +Y with its left side on -X: turn the character round,
    # then give each bone the roll of its counterpart and its name.
    turn = Matrix.Rotation(math.pi, 4, 'Z')
    for o in bodies+extra:
        o.data.transform(turn, shape_keys=True)
    arm.data.transform(turn)
    select([arm], arm)
    bpy.ops.object.mode_set(mode='EDIT')
    for b in arm.data.edit_bones:
        b.align_roll(Vector(RIG['axes'][RIG['bones'][b.name]]['z']))
    bpy.ops.object.mode_set(mode='OBJECT')
    for old_name in [b.name for b in arm.data.bones]:
        new_name = RIG['bones'][old_name]
        arm.data.bones[old_name].name = new_name
        for o in bodies+extra:
            group = o.vertex_groups.get(old_name)
            if group:
                group.name = new_name
    arm.name = arm.data.name = RIG['armature']
    # The game's own tools add its clips to this rest pose.
    arm.animation_data_clear()
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
select([arm]+bodies+extra, arm)
animated = bool(bpy.data.actions)
bpy.ops.export_scene.gltf(filepath=os.path.abspath(OUT), export_format='GLB', export_yup=True, use_selection=True,
                          export_materials='EXPORT', export_skins=True, export_morph=True, export_animations=animated,
                          export_def_bones=False, export_animation_mode='ACTIONS', export_image_format='AUTO', export_jpeg_quality=90)
json.dump(dict(texture=SIZE, uv_coverage=USED, missed=MISSED, masked=sorted(masked), meshes=sorted(o.name for o in bodies+extra)),
          open(os.path.splitext(os.path.abspath(OUT))[0]+'.json', 'w'))
