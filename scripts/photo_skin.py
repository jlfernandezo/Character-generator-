"""Optional, local frontal skin transfer. No photo or landmarks enter the recipe."""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates


def read(path):
    """Coordinates are in upright photo pixels, ordered from the viewer's left."""
    path = Path(path)
    cfg = json.loads(path.read_text(encoding='utf8'))
    if not isinstance(cfg, dict) or not isinstance(cfg.get('image'), str):
        raise ValueError('Falta image en el JSON de piel')
    if cfg.get('yaw',0):
        raise ValueError('--skin-photo requiere una referencia frontal')
    with Image.open(path.parent / cfg['image']) as src:
        im = ImageOps.exif_transpose(src).convert('RGBA')
    if 'mask' in cfg:
        if not isinstance(cfg['mask'], str):
            raise ValueError('mask debe ser una ruta')
        with Image.open(path.parent / cfg['mask']) as src:
            mask = ImageOps.exif_transpose(src).convert('L')
        if mask.size != im.size:
            raise ValueError('La máscara y la foto deben tener el mismo tamaño')
        im.putalpha(Image.fromarray(np.minimum(np.asarray(mask), np.asarray(im)[:,:,3])))
    try:
        pts = np.asarray([*cfg['eyes'], cfg['nose'], cfg['mouth']], float)
        strength = float(cfg.get('strength', .8))
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError('Se requieren eyes, nose y mouth en píxeles') from exc
    if not 0 < strength <= 1:
        raise ValueError('strength debe estar en (0, 1]')
    return im, *validate_points(pts,im.size), strength


def validate_points(pts, size):
    if pts.shape != (4,2) or not (np.isfinite(pts) & (pts >= 0) & (pts < size)).all():
        raise ValueError('Puntos fuera de la fotografía')
    left, right, nose, mouth = pts
    origin = (left+right)/2
    axis = (right-left)/2
    down = np.array([-axis[1], axis[0]])
    if axis[0] < 20 or abs(axis[1]) > .5*axis[0]:
        raise ValueError('Usa una foto frontal con los ojos de izquierda a derecha')
    offsets = (pts[2:]-origin) @ np.stack((axis,down)).T / (axis@axis)
    if not (.6 < offsets[0,1] < offsets[1,1]-.22 < 3.4 and
            np.max(abs(offsets[:,0])) < .55):
        raise ValueError('Revisa la base de la nariz y el centro de la boca')
    return origin, axis, down, nose, mouth


def landmarks(data):
    parts = {k: np.asarray(v) for s,k,v,_ in data
             if s == '01 Rostro' and k in ('Avellana','Labio','Comisuras')}
    iris = parts['Avellana']
    right = iris[iris[:,0]>0]
    eye = (right.min(0)+right.max(0))/2
    # The uppermost dark accents are the nostrils. Use the actual morphed mesh.
    nose = (eye[2]-parts['Comisuras'][:,2].max())/eye[0]+.14
    mouth = (eye[2]-np.median(parts['Labio'][:,2]))/eye[0]
    if not 0 < nose < mouth:
        raise ValueError('No se pudieron alinear los puntos faciales')
    return nose, mouth


def smooth(a):
    a = np.clip(a,0.,1.)
    return a*a*(3.-2.*a)


def project(source, anchors, pigment):
    """Transfer local contrast, suppressing broad light and preserving recipe color."""
    im, origin, axis, down, nose, mouth, strength = source
    nz, mz = anchors
    size = len(pigment)
    a = np.arange(size,dtype=np.float32)/(size-1)-.5
    x, y = 6.8*a[None,:], 8.4*a[:,None]
    # Piecewise linear registration between eyes, nasal base and lip centre.
    def component(i):
        center = np.interp(y,[-4,0,nz,mz,mz+4],
                           [origin[i]-4*down[i],origin[i],nose[i],mouth[i],mouth[i]+4*down[i]])
        return center + x*axis[i]
    coords = np.stack((component(1),component(0)))
    rgba = np.asarray(im)
    def sample(layer):
        return map_coordinates(layer, coords, output=np.float32, order=1, mode='constant')/255.
    alpha = rgba[:,:,3].astype(np.float32)/255.
    weight = sample(rgba[:,:,3])
    # Premultiply before interpolation so excluded pixels cannot bleed into the texture.
    rgb = np.stack([sample(rgba[:,:,i]*alpha) for i in range(3)],axis=2)
    rgb /= np.maximum(weight[:,:,None],1.e-5)
    u = abs(x)
    weight *= smooth((1.97-u)/.42)*smooth((y+1.85)/.45)*smooth((mz+.95-y)/.38)
    for dx,dy,w,h in [(u-1,y+.12,.79,.45), (x,y-mz,1.08,.47), (x,y-nz+.09,.56,.18)]:
        weight *= smooth(((dx/w)**2+(dy/h)**2-.84)/.65)
    # Suppress very dark hair, clipped highlights and the transition to the background.
    lum = rgb @ np.array([.299,.587,.114],np.float32)
    weight *= smooth((lum-.045)/.11)*smooth((.99-lum)/.12)
    if weight.mean() < .003:
        raise ValueError('La máscara no deja suficiente piel visible')
    radius = size/24
    norm = np.maximum(gaussian_filter(weight,radius),1.e-5)
    log_rgb = np.log(np.maximum(rgb,.035))
    detail = np.empty_like(rgb)
    for i in range(3):
        detail[:,:,i] = log_rgb[:,:,i]-gaussian_filter(log_rgb[:,:,i]*weight,radius)/norm
    gray = detail.mean(axis=2,keepdims=True)
    delta = np.clip(.72*detail+.42*gray,-.30,.21)
    # Fade inward only. Even a binary exclusion mask must not print its edges.
    distance = distance_transform_edt(weight > .10, sampling=(8.4,6.8))
    edge = smooth((distance/size-.025)/.29)
    fade = (smooth((weight-.1)/.83)*edge)[:,:,None]*strength
    return np.rint(np.clip(pigment*np.exp(fade*delta),0,255)).astype(np.uint8)


def bake(source, data, folder):
    path = folder/'pigment.png'
    with Image.open(path) as img:
        base = np.asarray(img)
    Image.fromarray(project(source, landmarks(data), base)).save(path,compress_level=2)
    (folder/'photo.flag').touch()
