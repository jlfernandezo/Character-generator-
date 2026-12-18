"""Bake skin detail in normalized face coordinates. Mesh UVs follow the expressions."""
from pathlib import Path
import numpy as np


def maps(seed, size):
    from scipy.ndimage import gaussian_filter
    rng = np.random.default_rng(seed+508)
    a = np.arange(size, dtype=np.float32)/(size-1)
    x = (a[None, :]-.5)*6.8
    z = (1-a[:, None]-.5)*8.4
    # One unit is the distance from the nose axis to the iris centre.
    def zone(cx, cz, sx, sz):
        return np.exp(-((abs(x)-cx)/sx)**2-((z-cz)/sz)**2)

    def field(radius):
        layer = gaussian_filter(rng.standard_normal((size,size), dtype=np.float32), radius)
        return layer/max(layer.std(), 1.e-6)

    forehead = zone(0, 1.15, 1.38, .93)
    nose = zone(0, -.58, .48, .86)
    cheek = zone(1.2, -.96, 1., .8)
    ear = zone(2.51, -.28, .38, 1.07)
    # Pores and shallow folds. Widths are fixed in face space, independent of map resolution.
    pores = np.minimum(field(size/1850)+.95, 0.)
    height = pores*(.7+.45*cheek+.34*nose) + field(size/365)*.098
    for i, center in enumerate((.97,1.19,1.42)):
        arc = center-.095*x*x+.03*np.sin(6*x+i)+.022*x
        height -= .85*zone(.25, arc, 1.12, .014)
    height -= .79*zone(.1+.074*z, .59, .016, .25)
    for tilt in (-.59, -.26, .17, .41):
        height -= .68*zone(1.64, tilt*(abs(x)-1.43)-.06, .22, .013)
    rough = .52-.12*forehead-.17*nose+.053*cheek+.034*field(size/86)-.057*pores
    scatter = .15+.18*ear+.16*zone(.32,-1.13,.25,.23)+.082*cheek
    # A separate lip strip occupies the bottom of both maps.
    lip = z < -3.74
    striae = np.sin(61*x+.21*np.sin(14*x)+.52*np.sin(22*z+2*x)+.38*field(size/62))
    height = np.where(lip, -.96*np.maximum(striae,0)**4+.08*pores, height)
    rough = np.where(lip, .345+.056*striae, rough)
    scatter = np.where(lip, .32, scatter)
    dy, dx = np.gradient(height)
    n = np.stack((-dx,dy,np.full_like(dx, 3.85)), axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    # The red channel is reserved for Blender SSS. glTF reads roughness G and metalness B.
    orm = np.stack((scatter, np.clip(rough,.28,.72), np.zeros_like(rough)), axis=-1)
    return np.rint((n+1)*127.5).astype('uint8'), np.rint(orm*255).astype('uint8')


def complexion(seed, size):
    """Linear reflectance multiplier, encoded in sRGB. Same pigment field at every LOD."""
    from scipy.ndimage import zoom
    from PIL import Image
    rng = np.random.default_rng(seed+807)
    n = 1024
    a = np.arange(n, dtype=np.float32)/(n-1)-.5
    x, z = 6.8*a[None,:], -8.4*a[:,None]
    def noise(k):
        return zoom(rng.standard_normal((k,k), dtype=np.float32), n/k, order=1)
    def patch(cx, cz, sx, sz):
        return np.exp(-((abs(x)-cx)/sx)**2-((z-cz)/sz)**2)
    # Uneven blood supply and small islands of melanin, independent of mesh density.
    flush = (.68*noise(25)+.47*noise(70)+.22*noise(225))
    freckles = np.zeros((n,n), np.float32)
    for _ in range(530):
        u = rng.normal(rng.choice([-1,1])*.92,.57)
        v = rng.normal(-.66,.27)
        i,j = round(n*(.5-v/8.4)),round(n*(.5+u/6.8))
        if 6 <= i < n-6 and 6 <= j < n-6:
            yy,xx = np.mgrid[-5:6,-5:6]
            freckles[i-5:i+6,j-5:j+6] += rng.uniform(.045,.34)*np.exp(
                -(xx**2+yy**2)/rng.uniform(.65,4.8))
    tone = .875+.03*noise(54)+.024*noise(183)+.017*noise(712)
    rgb = tone[:,:,None]*np.ones(3,np.float32)
    def apply(mask, tint):
        rgb[:] += mask[:,:,None]*np.array(tint,np.float32)
    apply(flush,(.018,-.041,-.031))
    apply(freckles,(-.67,-.93,-.98))
    # Soft orbital hollow, tear trough, nose wings and the groove under the lower lip.
    apply(patch(1.,.175,.59,.24),(-.32,-.38,-.35))
    apply(patch(.93,-.30+.14*(abs(x)-1.)**2,.51,.085),(-.14,-.16,-.11))
    apply(patch(.41,-1.21,.18,.19),(.025,-.13,-.105))
    apply(patch(.0,-1.46,.44,.12),(-.15,-.19,-.17))
    apply(patch(.0,-2.58,.54,.145),(-.17,-.19,-.18))
    # The bottom strip is reserved for lips, as in the normal/roughness maps.
    grooves = np.maximum(0,np.sin(94*x+1.6*np.sin(16*z)+noise(74)))**6
    rgb = np.where((z < -3.74)[:,:,None], (tone-.14*grooves)[:,:,None], rgb)
    srgb = 1.055*np.clip(rgb,.1,1.)**(1/2.4)-.055
    img = Image.fromarray(np.rint(srgb*255).astype('uint8'))
    return np.asarray(img.resize((size,size),Image.Resampling.LANCZOS))


def bake(folder, seed, cap):
    from PIL import Image
    normal, surface = maps(seed, 1536 if cap >= 80000 else 768 if cap >= 24000 else 384)
    for tag, image in [('normal',normal), ('surface',surface), ('pigment',complexion(seed,1024 if cap>=80000 else 512 if cap>=24000 else 256))]:
        Image.fromarray(image).save(folder/(tag+'.png'), compress_level=2)


def load():
    import bpy
    images = []
    for key in ('normal', 'surface', 'pigment'):
        image = bpy.data.images.load(str(Path(key+'.png').resolve()))
        if key != 'pigment':
            image.colorspace_settings.name = 'Non-Color'
        image.pack()
        images.append(image)
    return images


def apply(mesh, tree, bs, xyz, eye, images, lips):
    # Use the mesh at rest, never camera or world coordinates. U follows X, V follows Z.
    x = xyz[:,0]/eye[0]
    z = (xyz[:,2]-eye[2])/eye[0]
    u = np.clip(.5+x/6.8,.002,.998)
    v = np.clip(.5+z/8.4, .064, .998)
    if lips:
        u = .5+.45*x/max(.001, abs(x).max())
        v = .007+.04*(z-z.min())/max(.001,np.ptp(z))
    coord = np.column_stack((u,v)).astype('f')
    uv = mesh.uv_layers.new(name='UVMap')
    ids = np.empty(len(mesh.loops), np.int32)
    mesh.loops.foreach_get('vertex_index',ids)
    uv.data.foreach_set('uv',coord[ids].ravel())
    link = tree.links.new
    def node(kind,x,y):
        obj=tree.nodes.new(kind)
        obj.location=(x,y)
        return obj
    normal = node('ShaderNodeTexImage', -1160, -690)
    normal.image = images[0]
    converter = node('ShaderNodeNormalMap', -550, -720)
    converter.inputs['Strength'].default_value = .68 if lips else .52
    link(normal.outputs['Color'], converter.inputs['Color'])
    link(converter.outputs[0], bs.inputs['Normal'])
    surface = node('ShaderNodeTexImage', -1160, 810)
    surface.image = images[1]
    split = node('ShaderNodeSeparateColor', -680, 780)
    link(surface.outputs['Color'], split.inputs[0])
    link(split.outputs[1], bs.inputs['Roughness'])
    link(split.outputs[2], bs.inputs['Metallic'])
    link(split.outputs[0], bs.inputs['Subsurface Weight'])
    bs.inputs['Subsurface Scale'].default_value = .0016
    bs.inputs['Subsurface Radius'].default_value = (1.,.46,.24)

    pigment = node('ShaderNodeTexImage', -1160, 1240)
    pigment.image = images[2]
    mix = node('ShaderNodeMix', -260, 540)
    mix.data_type = 'RGBA'
    mix.blend_type = 'MULTIPLY'
    mix.inputs[0].default_value = 1.
    base = bs.inputs['Base Color']
    link(base.links[0].from_socket, mix.inputs[6])
    link(pigment.outputs['Color'], mix.inputs[7])
    link(mix.outputs[2], base)
