"""Bilinear skin footprints for the NPC bake and the final phone pass."""

import numpy as np


# A subpixel island may contain no texel centre. Cover the entire bilinear
# footprint, including slivers, using triangle vs pixel-square separation.
def hand_texels(size, triangles):
    result = np.zeros((size, size), bool)
    for tri in triangles * size - 0.5:
        x, y = np.maximum(0, np.ceil(tri.min(0) - 1.2).astype(int))
        u, v = np.minimum(size - 1, np.floor(tri.max(0) + 1.2).astype(int))
        gy, gx = np.ogrid[y : v + 1, x : u + 1]
        cover = np.ones((v - y + 1, u - x + 1), bool)
        for dx, dy in np.roll(tri, 1, axis=0) - tri:
            a = tri[:, 0] * dy - tri[:, 1] * dx
            pad = 1.2 * (abs(dx) + abs(dy))
            q = gx * dy - gy * dx
            cover &= (q >= a.min() - pad) & (q <= a.max() + pad)
        result[y : v + 1, x : u + 1] |= cover
    return result.ravel()


def finish(contact):
    """Restore local chroma after the atlas JPEG has gone through retarget."""
    from io import BytesIO
    from PIL import Image

    doc = contact.doc
    skin = doc['meshes'][contact.nodes[contact.names.index('piel')]['mesh']]
    primitive = skin['primitives'][0]
    pigment = doc['materials'][primitive['material']]['pbrMetallicRoughness']['baseColorTexture']
    source = doc['images'][doc['textures'][pigment['index']]['source']]
    view = doc['bufferViews'][source['bufferView']]
    offset = view.get('byteOffset', 0)
    end = offset + view['byteLength']
    image = Image.open(BytesIO(contact.data[offset:end])).convert('RGB')
    if image.width != image.height:
        raise ValueError('Se requiere un atlas NPC cuadrado')
    pixels = np.array(image).reshape(-1, 3)
    uv = contact.acc(primitive['attributes']['TEXCOORD_0'])
    area = hand_texels(image.width, uv[contact.used][contact.faces])
    # Preserve variations of illumination and keep colour close to the
    # actual pigment. Subsampled chroma can move a blue neighbouring
    # island's colour into an otherwise valid skin sample.
    base = np.median(pixels[area], axis=0)
    tone = pixels[area].sum(1) / max(base.sum(), 1)
    target = np.clip(tone, 0.88, 1.09)[:, None] * base
    pixels[area] = np.clip(np.clip(pixels[area], target - 5, target + 5), 0, 255)
    # JPEG chroma subsampling can also flip a near-tangent normal at
    # a seam. Restore its upper hemisphere on the same footprint.
    store_png(contact, source, pixels.reshape(image.height, image.width, 3))
    material = doc['materials'][primitive['material']]
    if 'normalTexture' in material:
        source = doc['images'][doc['textures'][material['normalTexture']['index']]['source']]
        view = doc['bufferViews'][source['bufferView']]
        offset = view.get('byteOffset', 0)
        normal = np.array(Image.open(BytesIO(contact.data[offset:offset + view['byteLength']])).convert('RGB'))
        if normal.shape[:2] != (image.height, image.width):
            raise ValueError('Los atlas de color y normales deben coincidir')
        patch = area.reshape(normal.shape[:2]) & (normal[:, :, 2] < 128)
        if patch.any():
            normal[patch, 2] = 255 - normal[patch, 2]
            store_png(contact, source, normal)


def store_png(contact, source, pixels):
    from io import BytesIO
    from PIL import Image

    doc = contact.doc
    view = doc['bufferViews'][source['bufferView']]
    offset = view.get('byteOffset', 0)
    end = offset + view['byteLength']
    stream = BytesIO()
    Image.fromarray(pixels).save(stream, format='PNG')
    data = stream.getvalue()
    source['mimeType'] = 'image/png'
    view['byteLength'] = len(data)
    padded = data + b'\0' * (-len(data) % 4)
    end += -end % 4
    delta = offset + len(padded) - end
    contact.data = contact.data[:offset] + padded + contact.data[end:]
    for other in doc['bufferViews']:
        if other.get('byteOffset', 0) >= end:
            other['byteOffset'] += delta
