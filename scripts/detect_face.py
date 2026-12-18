"""Create a private --skin-photo reference from one upright frontal photo."""
import argparse
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from photo_skin import validate_points


def detect(im):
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
        raise ValueError('Se requiere exactamente un rostro visible de frente')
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
    return dict(yaw=yaw, profile=profile.tolist(), eyes=eyes.tolist(), nose=nose.tolist(), mouth=mouth.tolist(),
                features={k:p[v].tolist() for k,v in pairs.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('--yaw',type=float,default=0.,
                        help='Giro en grados, positivo si la nariz apunta a la derecha de la imagen')
    parser.add_argument('--mask',type=Path)
    parser.add_argument('--out',required=True,type=Path)
    args = parser.parse_args()
    try:
        with Image.open(args.image) as src:
            im = ImageOps.exif_transpose(src)
        cfg = reference(detect(im), im.size, args.yaw)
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
