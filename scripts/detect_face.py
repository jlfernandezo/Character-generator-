"""Create a private --skin-photo reference from a frontal photo and optional additional views."""
import argparse
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from photo_skin import validate_points


def detect(im, *, spatial=False):
    try:
        from mediapipe.solutions.face_mesh import FaceMesh
    except ImportError:
        try:
            from mediapipe.python.solutions.face_mesh import FaceMesh
        except ImportError as exc:
            raise ValueError('Instala mediapipe==0.10.21 en el entorno del detector') from exc
    rgb = im.convert('RGB')
    rgb.thumbnail((1800,1800), Image.Resampling.LANCZOS)
    with FaceMesh(static_image_mode=True, max_num_faces=2, refine_landmarks=True) as model:
        faces = model.process(np.asarray(rgb)).multi_face_landmarks
    if not faces or len(faces) != 1:
        raise ValueError('Se requiere exactamente un rostro visible por foto')
    if spatial:
        return np.array([(p.x*im.width, p.y*im.height, p.z*im.width)
                         for p in faces[0].landmark])
    return np.array([(p.x*im.width,p.y*im.height) for p in faces[0].landmark])


def reference(points, size, yaw=0.):
    p = np.asarray(points, float)
    if p.shape != (478,2) or not np.isfinite(p).all():
        raise ValueError('Detección facial incompleta')
    eyes = p[[468,473]]
    nose = p[2]
    mouth = p[[13,14]].mean(axis=0)
    if yaw == 0:
        validate_points(np.vstack((eyes,nose,mouth)), size)
    elif not 20 <= abs(yaw) <= 45:
        raise ValueError('Usa 0 para frente o un giro de 20 a 45 grados')
    # Midline points remain visible on either side. Keep them in image space.
    profile = p[[168,195,4,13,199]]
    if (profile < 0).any() or (profile >= size).any():
        raise ValueError('Encuadra el rostro completo')
    # Keep only pairs needed for frontal proportions. Never save the whole mesh.
    pairs = {'eye_left':[33,133], 'eye_right':[362,263], 'nose_wings':[98,327],
             'lip_corners':[61,291], 'lip_gap':[13,14],
             'lid_left':[159,145], 'lid_right':[386,374]}
    out = dict(yaw=yaw, profile=profile.tolist(), eyes=eyes.tolist(), nose=nose.tolist(), mouth=mouth.tolist(),
               features={k:p[v].tolist() for k,v in pairs.items()})
    if yaw == 0:
        # Face outline, without the ears; at the bottom it follows a beard if there is one.
        out['outline'] = dict(contour=p[FACE_OVAL].tolist(), chin=p[152].tolist())
    return out


# MediaPipe Face Mesh contour of the face, in order around it.
FACE_OVAL = [10,338,297,332,284,251,389,356,454,323,361,288,397,365,379,378,400,377,152,148,176,149,150,136,
             172,58,132,93,234,127,162,21,54,103,67,109]
# Points that are bare skin in almost every face: nose bridge and tip, forehead, cheeks.
SKIN_SAMPLES = [195,5,4,151,50,280]


def skin_mask(im, points):
    """Grey mask of usable skin: face contour, colour close to the bare skin samples, eyes and mouth out.

    Beards, hair, glasses frames and lens glare fail the colour test on their own."""
    from PIL import ImageDraw, ImageFilter
    p = np.asarray(points, float)
    rgb = np.asarray(im.convert('RGB'), np.float32)
    h, w = rgb.shape[:2]
    eyes = p[[468,473]]
    iod = float(np.linalg.norm(eyes[1]-eyes[0]))
    if iod < 10:
        raise ValueError('Rostro demasiado pequeño para una máscara')
    shape = Image.new('L', (w, h), 0)
    draw = ImageDraw.Draw(shape)
    draw.polygon([tuple(p[i]) for i in FACE_OVAL], fill=255)
    # Eyes with room for glasses lenses: skin seen through glass is tinted and reflects.
    for (cx, cy), rx, ry in [(eyes[0], .55, .38), (eyes[1], .55, .38), (p[[13,14]].mean(0), .5, .24)]:
        draw.ellipse([cx-rx*iod, cy-ry*iod, cx+rx*iod, cy+ry*iod], fill=0)
    r = max(2, int(.05*iod))
    samples = np.concatenate([rgb[max(0,int(y)-r):int(y)+r, max(0,int(x)-r):int(x)+r].reshape(-1,3) for x, y in p[SKIN_SAMPLES]])
    ref = np.median(samples, 0)
    lum = rgb.sum(-1)+1
    chroma = rgb/lum[..., None]
    near = (np.abs(chroma-ref/(ref.sum()+1)).max(-1) < .035) & (lum/(ref.sum()+1) > .55) & (lum/(ref.sum()+1) < 1.5)
    keep = (np.asarray(shape) > 0) & near
    out = Image.fromarray((keep*255).astype(np.uint8))
    size = 2*max(1, int(.012*iod))+1
    out = out.filter(ImageFilter.MinFilter(size)).filter(ImageFilter.MaxFilter(size)).filter(ImageFilter.MinFilter(size))
    out = out.filter(ImageFilter.GaussianBlur(max(1., .015*iod)))
    colour = np.median(rgb[np.asarray(out) > 200], 0) if (np.asarray(out) > 200).sum() > 50 else ref
    return out, '%02x%02x%02x' % tuple(int(round(c)) for c in np.clip(colour, 0, 255))


def beard_reach(im, points):
    """How far dark hair runs below the chin point, in iris distances; None without a beard
    there or when it never ends (a beard over a dark collar cannot be told apart)."""
    p = np.asarray(points, float)
    grey = np.asarray(im.convert('L'), np.float32)
    eyes = p[[468,473]]
    iod = float(np.linalg.norm(eyes[1]-eyes[0]))
    axis = (eyes[1]-eyes[0])/iod
    down = np.array([-axis[1], axis[0]])
    r = max(2, int(.03*iod))
    def lum(q):
        x, y = int(round(q[0])), int(round(q[1]))
        patch = grey[max(0,y-r):y+r+1, max(0,x-r):x+r+1]
        return float(np.median(patch)) if patch.size else np.nan
    skin = np.nanmedian([lum(q) for q in p[SKIN_SAMPLES]])
    dark = lambda d: lum(p[152]+down*d*iod) < .5*skin
    if not dark(0.):
        return None
    step, d, light = .02, 0., 0
    while d < .6:
        d += step
        light = light+1 if not dark(d) else 0
        if light == 2:
            return round(d-2*step, 3)
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('--more', type=Path, nargs='+',
                        help='Fotos adicionales de la misma persona con distintos giros')
    parser.add_argument('--yaw',type=float,default=0.,
                        help='Giro en grados, positivo si la nariz apunta a la derecha de la imagen')
    parser.add_argument('--mask',type=Path,help='Máscara propia en escala de grises, del tamaño de la foto')
    parser.add_argument('--auto-mask',type=Path,help='Crear aquí una máscara de la piel útil (sin barba, pelo, lentes, ojos ni boca)')
    parser.add_argument('--out',required=True,type=Path)
    args = parser.parse_args()
    try:
        with Image.open(args.image) as src:
            im = ImageOps.exif_transpose(src)
        if args.mask and args.auto_mask:
            raise ValueError('Usa --mask o --auto-mask, no ambas')
        if args.more:
            from face_scan import reconstruct
            paths = [args.image, *args.more]
            if args.yaw or len(paths) > 12 or len(set(p.resolve() for p in paths)) != len(paths):
                raise ValueError('Usa de 2 a 12 fotos distintas, frontal primero, sin --yaw')
            front = detect(im, spatial=True)
            points = front[:, :2]
            cfg = reference(points, im.size)
            others = []
            for index, path in enumerate(args.more, 2):
                with Image.open(path) as src:
                    try:
                        others.append(detect(ImageOps.exif_transpose(src), spatial=True))
                    except ValueError as exc:
                        raise ValueError(f'Foto {index}: {exc}') from exc
            fused, scan = reconstruct(front, others)
            # Keep original pixels for skin projection. Only fitting uses the fusion.
            scan['fit'] = reference(fused, im.size)
            cfg['scan'] = scan
        else:
            points = detect(im)
            cfg = reference(points, im.size, args.yaw)
        if args.auto_mask:
            if args.auto_mask.exists():
                raise ValueError('La máscara ya existe: '+str(args.auto_mask))
            mask, tone = skin_mask(im, points)
            mask.save(args.auto_mask)
            args.mask = args.auto_mask
            # Median of the masked photo: lit, so usually a little lighter than the albedo.
            cfg['skin_photo_rgb'] = tone
        if 'outline' in cfg:
            reach = beard_reach(im, points)
            if reach is not None:
                cfg['outline']['beard_below'] = reach
        cfg['image'] = os.path.relpath(args.image.resolve(), args.out.parent.resolve())
        if args.mask:
            with Image.open(args.mask) as mask:
                if ImageOps.exif_transpose(mask).size != im.size:
                    raise ValueError('La máscara y la foto deben tener el mismo tamaño')
            cfg['mask'] = os.path.relpath(args.mask.resolve(), args.out.parent.resolve())
        with args.out.open('x',encoding='utf8') as out:
            json.dump(cfg,out,indent=2,allow_nan=False)
    except (ValueError,OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
