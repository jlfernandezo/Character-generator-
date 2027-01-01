"""MakeHuman CC0 tiles and portrait controls. Runs in the generator, outside Blender."""

from pathlib import Path
from functools import lru_cache
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
from scipy.interpolate import CubicSpline

ROOT = Path(__file__).resolve().parents[1] / "assets" / "makehuman"


TILES = (
    "female",
    "male",
    "depth",
    "wool",
    "knit",
    "cargo", "denim", "mesh", "jersey", "cap",
    "strands",
    "eyebrows01",
    "eyebrows03",
    "eyelashes01",
    "beard",
)


def installed():
    return (ROOT / "sections.npz").exists() and all((ROOT / (name + ".jpg")).is_file() for name in TILES)


@lru_cache(None)
def tile(name):
    with Image.open(ROOT / (name + ".jpg")) as img:
        return np.asarray(img, dtype=np.float32)


def smooth(x):
    t = np.clip(x, 0, 1)
    return t * t * (3 - 2 * t)


def skin_detail(image, axis):
    """Separate fine variation from expression shadows at the scale of the face."""
    from scipy.ndimage import gaussian_filter

    rgba = np.asarray(image, dtype=np.float32) / 255
    weight = rgba[..., 3]
    radius = max(1.0, np.linalg.norm(axis) * 0.045)
    norm = gaussian_filter(weight, radius)
    detail = np.empty_like(rgba[..., :3])
    for k in range(3):
        channel = rgba[..., k]
        local = gaussian_filter(channel * weight, radius) / np.maximum(norm, 1.0e-5)
        detail[..., k] = np.clip(channel - local, -0.045, 0.045)
    detail *= smooth((norm - 0.15) / 0.65)[..., None]
    detail[weight == 0] = 0
    return np.rint(255 * detail).astype(np.int8)


def prepare(folder, recipe, photo):
    # NumPy only inside Blender. Store the masks in the temporary bake directory.
    data = dict(
        tone=tile(recipe["sex"]),
        maturity=np.clip((recipe.get("skin_age", 32)-24)/50, 0., 1.),
        skin=np.array(list(bytes.fromhex(recipe["skin"]))),
        wool=tile("wool"),
        knit=tile("knit"),
        cargo=tile("cargo"), denim=tile("denim"), mesh=tile("mesh"),
        jersey=tile("jersey"), bottom=recipe["bottom"], top=recipe["top"],
    )
    if photo is not None:
        im, origin, axis, down, nose, mouth, strength = photo
        data.update(
            photo=np.asarray(im),
            photo_detail=skin_detail(im, axis),
            origin=origin,
            axis=axis,
            down=down,
            nose=nose,
            mouth=mouth,
            strength=strength,
        )
    np.savez(folder / "portrait.npz", **data)


def facial_surface(x, h, original):
    """Depth in design cm, registered to the bridge, tip, alae and lip seam."""
    from scipy.ndimage import gaussian_filter
    from scipy.interpolate import PchipInterpolator

    x, h = np.broadcast_arrays(x, h)
    u = np.abs(x)
    row = PchipInterpolator(
        [-12, -10, -8, -6.6, -5, -4.25, -3.48, 0, 2, 10],
        [1319, 1190, 1095, 1014, 927, 887, 822, 612, 492, 0],
    )(np.clip(h, -12, 10))
    # The normalized map is 0.025 cm per level. Symmetrize the two sides.
    data = tile("depth")
    depth = gaussian_filter((data + data[:, ::-1]) * 0.5, 2.0)
    d = map_coordinates(
        depth,
        [(row * 0.3).ravel(), (149.5 + u * 17.4).ravel()],
        order=1,
        mode="nearest",
    ).reshape(x.shape)
    surface = 8.34 + 0.025 * d
    # Avoid reprojecting the open eye sockets, lip seam or edge of the crop.
    central = np.exp(-((u / 1.31) ** 4))
    weight = (
        smooth((6.4 - u) / 1.9)
        * smooth((h + 8.8) / 2.7)
        * (
            central * smooth((1.8 - h) / 1.8)
            + (1 - central) * smooth((-h - 0.48) / 1.42)
        )
    )
    # Keep a smooth nasion and a round tip even with low-resolution depth tiles.
    bridge = PchipInterpolator(
        [-6.5, -5.1, -4.65, -4.14, -3.55, -3.2, -2.35, -1.15, 0, 1.8],
        [13.04, 12.76, 12.79, 13.55, 14.28, 14.25, 13.81, 13.12, 12.61, 12.89],
    )(np.clip(h, -6.5, 1.8))
    width = 1.10 + 0.26 * np.exp(-(((h + 3.5) / 0.94) ** 2))
    nose = 12.03 + 0.47 * np.exp(-(((h + 4.95) / 1.45) ** 2))
    nose = nose + (bridge - nose) * np.exp(-((x / width) ** 2))
    nose += 0.74 * np.exp(-(((u - 1.28) / 0.55) ** 2) - ((h + 3.99) / 0.57) ** 2)
    nose_mask = smooth((2.48 - u) / 1.18) * smooth((h + 5.62) / 1.06)
    surface += nose_mask * (nose - surface)
    # Blend out the lip relief already provided by separate lip surfaces.
    weight *= 1 - 0.94 * np.exp(-((x / 3.25) ** 4) - ((h + 6.55) / 1.35) ** 2)
    # Pair of soft ridges above the upper lip, fading out at both ends.
    groove = np.exp(-(((h + 5.36) / 0.56) ** 2))
    ridge = np.exp(-(((u - 0.48) / 0.24) ** 2))
    philtrum = groove * (0.070 * ridge - 0.044 * np.exp(-((x / 0.32) ** 2)))
    # A shallow alar sulcus, canine fossa and zygomatic arch in the same
    # coordinate frame as the nostrils. Never displace the scalp or ears.
    def patch(cx, cz, sx, sz):
        return np.exp(-((u-cx)/sx)**2 - ((h-cz)/sz)**2)
    planes = (.078*patch(4.6,-2.16,2.25,2.15) + .055*patch(5.1,-5.5,1.9,2.3)
              - .12*patch(1.83-.21*(h+4),-4.06,.25,.61)
              - .045*patch(2.33,-4.95,.78,1.14))
    return original + weight * (surface - original) + philtrum + planes


def sculpt(points, smile):
    x, y, z = points.T
    x = x + 1
    h = z - 167
    u = abs(x)
    side = smooth((y - 4) / 4)
    # Round the mastoid transition behind each ear and soften the gonial
    # angle without widening the chin or moving the upper cap attachment.
    mastoid = np.exp(-((u-6.1)/1.55)**2-((h+4.5)/2.35)**2-((y-1.6)/3.4)**2)
    angle = np.exp(-((u-5.2)/1.65)**2-((h+8.4)/1.6)**2-((y-6)/3.1)**2)
    points[:, 0] += np.sign(x)*(.17*mastoid - .14*angle)
    points[:, 2] += .21*angle
    # Move the corners and adjacent tissue together without squeezing the jaw.
    lips = np.exp(-(((h + 6.55) / 1.85) ** 2) - (x / 4.25) ** 4) * side
    cheeks = np.exp(-(((u - 3.9) / 2.0) ** 2) - ((h + 3.6) / 2.3) ** 2) * side
    # Support the corners from below and round the chin under the lower lip.
    chin = np.exp(-((x / 3.15) ** 2) - ((h + 9.42) / 1.74) ** 2) * side
    points[:, 1] += (
        0.38 * chin
        + 0.25 * np.exp(-(((u - 3.0) / 2.2) ** 2) - ((h + 5.4) / 2.4) ** 2) * side
    )
    points[:, 2] += 0.34 * smooth((-h - 7.6) / 3.3) * side
    points[:, 0] += smile * x * 0.128 * lips
    points[:, 1] += smile * (0.13 * cheeks - 0.085 * lips)
    points[:, 2] -= 0.32 * side * np.exp(-((x / 2.1) ** 4) - ((h + 3.82) / 1.87) ** 2)
    points[:, 2] += smile * (0.49 * lips * (u / 2.55) ** 2 + 0.14 * cheeks)
    return points


def fibers(recipe, tiles, path):
    side = 2048
    atlas = Image.new("RGBA", (side, side))
    base = np.array(list(bytes.fromhex(recipe["hair"])), float)
    rng = np.random.default_rng(recipe["seed"])
    for key, (x0, y0, x1, y1) in tiles.items():
        w, h = round((x1 - x0) * side), round((y1 - y0) * side)
        y, x = np.mgrid[:h, :w]
        x = x / w
        y = y / h

        def read(name, u=x, v=y):
            data = tile(name)
            return (
                map_coordinates(
                    data,
                    [v * (len(data) - 1), u * (data.shape[1] - 1)],
                    order=1,
                    mode="reflect",
                )
                / 255
            )

        noise = rng.normal(size=x.shape)
        if key.startswith("brow"):
            a = read("eyebrows01" if recipe["sex"] == "female" else "eyebrows03")
            rgb = np.minimum(base * 0.76 + 9, [74, 46, 32])
            value = 1 + 0.22 * noise
        elif key == "lash":
            a = np.maximum(read("eyelashes01") * 1.5, smooth((y - 0.79) / 0.16))
            rgb = np.array([31, 18, 15])
            value = 1 + 0.12 * noise
        elif key in ("beard", "moustache"):
            u = x + 0.013 * np.sin(9 * y + 11 * x)
            grain = read("beard", abs((u * 3.7) % 2 - 1), y)
            # Break up the alpha-test boundary with curved, oriented tufts.
            # A local random stream keeps the neighbouring cards unchanged.
            hair = np.random.default_rng(recipe["seed"] + 173)
            rows = 18 if key == "beard" else 6
            bend = x + .006*np.sin(16*x+13*y)+.003*np.sin(31*x-17*y)
            tuft = map_coordinates(hair.normal(size=(rows, w//3)),
                                   [rows*y, bend*w/3], order=1, mode="reflect")
            clump = map_coordinates(hair.normal(size=(4, 56)), [4*y, bend*56], order=1, mode="reflect")
            root = y + .043*tuft + .041*clump
            body = smooth((root+.023)*4.5)*smooth((1-y + .043*tuft)*5)
            body *= smooth((.5-abs(x-.5)+.014*tuft)*13)
            a = body*(.60+.26*grain+.23*tuft+.13*noise)
            value = .78+.51*grain+.31*tuft+.16*noise
            rgb = base*1.27+5
        else:
            # Seeded bundles of different widths replace periodic stripes
            # that beat against the card grid at game distance.
            strand_rng = np.random.default_rng(recipe["seed"] + w + round(x0*side))
            u = x + .025*np.sin(5*y + 4*x) + .004*np.sin(15*y + 23*x)
            def bundle(rows, count):
                return map_coordinates(strand_rng.normal(size=(rows,count)),
                                       [y*rows, u*count], order=1, mode="reflect")
            lock = bundle(4, 26)
            fiber = bundle(7, 170)
            edge = smooth((np.minimum(x, 1-x)+.018*lock)*8)
            tips = smooth((y+.045*lock+.043*fiber-.012)*7)
            a = edge*tips*smooth((1-y+.02*fiber)*7)
            if key == "wisp":
                a *= smooth((fiber+.44*lock+.64)*1.4)
            value = (.88+.13*lock+.13*fiber+.035*noise+.20*read("strands", u, y))
            value *= (.97-.16*y)
            rgb = base * 1.06 + 4
        color = rgb * value[:, :, None]
        gray = recipe.get("hair_gray", 0)
        if gray and key != "lash":
            # Seed a separate field so canities never change the alpha atlas.
            # Irregular short tufts follow the growth direction and break up
            # the repeated beard UVs without imposing stripes on the jaw.
            field = np.random.default_rng(recipe["seed"] + 71 + round(10000*x0+100*y0))
            depth = 22 if key in ("beard", "moustache") else 7
            jitter = map_coordinates(field.normal(size=(depth, max(8,w//3))),
                                     [depth*y, (x+.012*np.sin(8*y+19*x))*w/3],
                                     order=1, mode="reflect")
            mix = np.clip(gray + 1.45*gray*(1-gray)*jitter, 0, 1)
            if key.startswith("brow"):
                mix *= .59
            if key in ("beard", "moustache"):
                patch = map_coordinates(field.normal(size=(5, 26)), [5*y, 26*x], order=1, mode="reflect")
                mix *= np.clip(.54 + .30*smooth((1-y)*3) + .25*patch, .2, 1.)
            silver = np.clip(89 + 55*value + 25*jitter, 65, 210)
            color += (silver[:,:,None] - color) * mix[:,:,None]
        # MASK coverage becomes binary at runtime. Carry partial skin
        # colour in the sparse roots so mipmaps retain a soft transition.
        if key in ("beard", "moustache", "edge"):
            if key == "edge":
                blend = .55*smooth((.21-y-.028*fiber)/.16)
            else:
                blend = .62*smooth((.36-root)/.31)
                blend += .35*smooth((y-.79)/.21)
            skin = np.array(list(bytes.fromhex(recipe["skin"])), float)
            color += (skin*.86-color)*blend[:,:,None]
        rgba = np.dstack((color, 255 * a))
        atlas.paste(
            Image.fromarray(np.clip(rgba, 0, 255).astype("uint8")),
            (round(x0 * side), round(y0 * side)),
        )
    atlas.save(path)


def waves(material):
    """Layered ribbons in head space. Positive local Y faces the camera."""
    import groom
    from numpy import sin, cos

    def emit(q, tile):
        local = (q[:, :, [0, 2, 1]] - [0, -34, 1571]) * [0.101, -0.102, 0.104]
        groom.card(material, local[::-1], tile, True)

    def lock(path, width, phase, kind="lock", n=13):
        t, x = np.mgrid[0 : 1 : complex(n), -1:1:3j]
        q = CubicSpline(np.linspace(0, 1, len(path)), path)(t)
        q[:, :, 0] += (
            width * x * (1 - 0.92 * t**5)
            + 3 * sin(7 * t + phase)
            + smooth((t - 0.33) / 0.38)
            * (15 if n > 8 else 1)
            * sin(15 * t + phase * 0.73)
        )
        q[:, :, 2] += (
            2 * x * x
            + width * 0.51 * x * sin(11 * t + phase)
            + smooth((t - 0.38) / 0.45) * 7 * cos(16 * t + phase)
        )
        if n <= 8:
            # Keep the bangs above the forehead after the female head morph.
            q[:, :, 2] -= 16 + 3 * np.sin(t * np.pi)
            q[:, :, 0] += 2 * np.sin(phase + t * 5)
        else:
            q[:, :, 0] += (
                np.sign(q[:, :, 0]) * 4 * np.exp(-(((q[:, :, 1] - 1575) / 58) ** 2))
            )
        emit(q, kind)

    # A parted crown transitions into both sets of longer ribbons.
    for j in range(18):
        t, x = np.mgrid[0:1:7j, -1:1:3j]
        az = j * np.pi / 9 + x * 0.31 + 0.12 * np.sin(t * np.pi)
        b = 0.43 + 1.15 * t
        q = np.stack(
            [
                93 * np.sin(az) * np.cos(b),
                1584 + 119 * np.sin(b),
                -12 - 111 * np.cos(az) * np.cos(b),
            ],
            2,
        )
        emit(q[::-1], "lock")
    for j in range(15):
        t, x = np.mgrid[0:1:11j, -1:1:3j]
        u = 1.35 + j * 0.256 + x * 0.30
        r = sin(1.58 * np.minimum(1, t * 2.6) + 0.39 * (1 - t)) * (
            90 + 16 * t + 6 * sin(15 * t + j) + 8 * t * sin(22 * t + j * 0.6)
        )
        emit(
            np.stack(
                [
                    r * sin(u),
                    1675 - (341 + 21 * sin(9 * j)) * t,
                    -6 - r * cos(u) * 1.14 + 40 * t**3,
                ],
                2,
            ),
            "lock",
        )
    for side in [-1, 1]:
        for j in range(6):
            a = j / 5
            phase = side * 1.6 + 1.9 * j
            path = [
                [side * b, y, z]
                for b, y, z in [
                    (11 + a * 14, 1691, -40),
                    (48 + 5 * a, 1648, -81 + 50 * a),
                    (73 + 19 * a, 1570, -72 + 61 * a),
                    (70 + 25 * a + 8 * sin(phase), 1505, -77 + 53 * a),
                    (88 + 20 * a + 9 * cos(phase), 1442, -77 + 23 * a),
                    (84 + 39 * a + 10 * sin(phase), 1384, -96 + 18 * a),
                    (83 + 41 * a + 14 * cos(phase), 1332, -132 + 15 * a),
                    (
                        64 + 57 * a + 20 * sin(phase),
                        1253 + 45 * a + 34 * cos(phase),
                        -150 + 18 * a,
                    ),
                ]
            ]
            lock(path, 14 + 3 * sin(phase), phase, "wisp" if j == 1 else "lock", 18)
            h = 1581 + 8 * sin(j * 7 + side) + 3 * side - 21 * a**5
            path = [
                [side * b, y, z]
                for b, y, z in [
                    (6 + 13 * a, 1680, -43),
                    (9 + a * 29, 1674, -87 + 15 * a),
                    (6 + a * 42, 1641, -111 + 20 * a),
                    (3 + a * 46, 1612, -115 + 19 * a),
                    (4 + a * 48 + 6 * sin(j * 7 + side), h, -109 + 18 * a),
                ]
            ]
            lock(
                path,
                5.3 + 2 * sin(a * np.pi),
                j + side,
                "lock" if j in (2, 4, 5) else "wisp",
                7,
            )
        for j in range(5):
            a = j / 4
            path = [
                [side * b, y, z]
                for b, y, z in [
                    (10, 1685, -37),
                    (58, 1626, -61 + 30 * a),
                    (86, 1570, -36 + 36 * a),
                    (83, 1480, -47 + 43 * a),
                    (97, 1420, -54 + 45 * a),
                    (117, 1380, -64 + 44 * a),
                    (121, 1335, -113 + 32 * a),
                    (105, 1300 + j * 7, -136 + 18 * a),
                ]
            ]
            lock(path, 16, side * 2 + j, "lock", 12)


def crown(t, height):
    """CC0 crown radii sampled from centre front to centre back."""
    rows = np.array(
        [
            [1.022, 0.959, 1.004, 1.029, 0.967],
            [0.989, 0.963, 1.010, 1.035, 0.968],
            [0.901, 0.937, 0.946, 0.945, 0.889],
            [0.710, 0.735, 0.780, 0.750, 0.664],
            [0.439, 0.455, 0.456, 0.449, 0.428],
            [0, 0, 0, 0, 0],
        ]
    )
    angles = np.linspace(0, np.pi, 5)
    r = np.array([np.interp(abs(t), angles, row) for row in rows])
    return 0.48 * np.interp(height, [0, 0.24, 0.53, 0.78, 0.94, 1], r) + 0.52 * np.sqrt(
        max(0, 1 - height**2)
    )


def trousers(side, pant, hem, recipe):
    """Design a half seat sharing three centre seams with its mirror."""
    n = 24
    arc = 18
    heights = np.array([hem, hem + 3, hem + 6, 22, 32, 41, 47, 50, 54, 60, 67, 73, 76])
    heights = np.unique(heights[heights >= hem])
    t = np.arange(n) * 2 * np.pi / n - np.pi / 4
    rings = pant(side * t[None, :], heights[:, None])
    # Avoid crossing the inner thighs where they start to meet.
    rings[:, :, 0] = side * np.maximum(side * rings[:, :, 0], 0.33)
    theta = np.linspace(0, np.pi, arc + 1)
    upper = []
    for z, w, d in [
        (79, 19.6, 11.5),
        (83, 19.3, 11.8),
        (89, 18.6, 12.3),
        (94, 17.8, 11.6),
        (99, 16.4, 10.8),
        (102, 15.7, 10.1),
    ]:
        width = w * (1 + 0.62 * (recipe["build"] - 1)) * recipe["hips"]
        row = np.stack(
            [
                side * width * np.sin(theta) ** 0.94,
                -0.55 + d * np.cos(theta) * (1 + 0.45 * (recipe["build"] - 1)),
                np.full_like(theta, z),
            ],
            1,
        )
        if recipe["bottom"] == "jeans":
            from mh_cloth import drape
            ease = 4 * drape("jeans", theta, z, 79, 102)
            row[:,0] += side*ease*np.sin(theta)
            row[:,1] += ease*np.cos(theta)
        row[[0, -1], 0] = 0
        if z == 79:
            row = 0.36 * rings[-1, : arc + 1] + 0.64 * row
            row[[0, -1]] = [[0, 8.3, 79], [0, -9.3, 79]]
            a = np.linspace(0, np.pi, n - arc + 1)[1:-1]
            bridge = np.stack([0 * a, -0.5 - 8.8 * np.cos(a), 79 - 2.1 * np.sin(a)], 1)
            rings = np.concatenate([rings, np.vstack([row, bridge])[None, :, :]])
        upper.append(row)
    return rings, np.asarray(upper)
