"""Build the optional portrait tiles from pinned MakeHuman CC0 packs."""

import argparse, hashlib, io, zipfile, shutil, tempfile
from urllib.request import urlopen
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from mh_finish import ROOT

SHA256 = {
    "base.obj": "8e761e6624b8f54536409135d1636da63b32486a90d4897f84e121d144f6fb4c",
    "hats01.zip": "97b70d7bd90e74ee87a49faeb7c4a1b2762b311902974db575851daaae05b50e",
    "bodyparts05.zip": "262bba42246f85b2a91f493dd920296b258a3b4544eb495c91c4d08e57c528fd",
    "eyebrows01.zip": "5425891dce613bef85c7117f7843cd49d57d1fb28127e76d77d2a2eaccb4fe78",
    "eyelashes01.zip": "b7b5eb97cfb930d93e8c067885801443bcab2dcbbe6c2c2cfff7ad87992077e8",
    "hair01.zip": "49445d69848a313ec41a9970f6a0fe4bcf925c9f1c6ef40a76f119c2e07940c9",
    "pants01.zip": "e4e0ec60db34f279be291a83cfd7b342a7c5cf09bb7676682a5f39f4f6ac4ad9",
    "shirts01.zip": "a5a723b0e84a109bb190fcfeac7f1de4138d875da3e30fe5b3340eac9f38bcd3",
    "skins01.zip": "7495ab99287053bd19ff1636114e64b608994d9f7437fea6cc75ea387f96dba9",
    "skins02.zip": "1613f1ef3afca53094511d26620ed7cf1d2dedc29ed3d384d60bdebe250698ae",
}


def sources(folder, download):
    for name, digest in SHA256.items():
        path = folder / name
        if not path.is_file() and download:
            k = path.stem
            url = (
                "https://raw.githubusercontent.com/makehumancommunity/makehuman/master/makehuman/data/3dobjs/base.obj"
                if name == "base.obj"
                else f"https://files.makehumancommunity.org/asset_packs/{k}/{k}_cc0.zip"
            )
            print("Descargando", name, flush=True)
            with urlopen(url, timeout=120) as response, tempfile.NamedTemporaryFile(
                dir=folder, delete=False
            ) as out:
                shutil.copyfileobj(response, out)
            Path(out.name).replace(path)
        if not path.is_file():
            raise SystemExit(
                f"Falta {path}. Usa --download o proporciona los paquetes CC0 en --source."
            )
        h = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                h.update(chunk)
        if h.hexdigest() != digest:
            raise SystemExit(
                f"Versión o contenido incorrecto en {path}. Revisa el archivo antes de continuar."
            )


def mh(folder, pack, file):
    with zipfile.ZipFile(folder / (pack + ".zip")) as z:
        return z.read(next(p for p in z.namelist() if p.endswith(file)))



def garment_tiles(folder, root):
    # Interior fabric only, excluding seams, lettering and graphics.
    for name, pack, path, box in [
        ("cap", "hats01", "toigo_maga_hat/maga-hatdiff.jpg", (.15,.59,.36,.73)),
        ("denim", "pants01", "cortu_jeans_shorts/jean_shorts_diff.png", (.083,.436,.32,.614)),
        ("jersey", "shirts01", "toigo_basic_tucked_t-shirt/T-shirt_basic.png", (.19,.18,.47,.40)),
        ("mesh", "shirts01", "namuhekam_male_polo_shirt/Polo_Base_Color.png", (.06,.15,.28,.37)),
    ]:
        im = Image.open(io.BytesIO(mh(folder, pack, path))).convert("L")
        crop = im.crop(tuple(round(a*b) for a,b in zip(box, im.size*2)))
        data = np.asarray(crop, float)
        weave = data - gaussian_filter(data, 6)
        values = 128 + 40 * weave / max(weave.std(), .01)
        Image.fromarray(np.clip(values,0,255).astype("uint8")).resize(
            (240,240), Image.Resampling.LANCZOS
        ).save(root / (name+".jpg"), quality=92)


def face(folder):
    v = []
    uv = []
    f = []
    group = ""
    for l in (folder / "base.obj").read_text().splitlines():
        if l.startswith("v "):
            v.append(list(map(float, l.split()[1:])))
        if l.startswith("vt "):
            uv.append(list(map(float, l.split()[1:3])))
        if l.startswith("g "):
            group = l.split()[1]
        if group == "body" and l.startswith("f "):
            a = [[int(i) - 1 for i in t.split("/")] for t in l.split()[1:]]
            f.extend([a[:3], [a[2], a[3], a[0]]])
    v = np.array(v)
    uv = np.array(uv)
    f = np.array(f)
    p = v[f[:, :, 0]]
    t = uv[f[:, :, 1]]
    keep = (p[:, :, 1].min(1) > 5.8) & (p[:, :, 2].min(1) > 0.3)
    p = p[keep]
    t = t[keep]

    from scipy.ndimage import distance_transform_edt

    P = p.copy()
    P[:, :, 0] = 500 + p[:, :, 0] * 600
    P[:, :, 1] = (8.3 - p[:, :, 1]) * 600
    buf = np.full((1320, 1000, 3), -10.0)
    for tri, uvs in zip(P, t):
        (a, b), (c, d), (e, f) = tri[:, :2]
        det = (d - f) * (a - e) + (e - c) * (b - f)
        if abs(det) < 1e-6:
            continue
        x0, y0 = np.maximum(0, np.floor(tri[:, :2].min(0)).astype(int))
        x1, y1 = np.minimum([999, 1319], np.ceil(tri[:, :2].max(0)).astype(int))
        if x1 < x0 or y1 < y0:
            continue
        y, x = np.mgrid[y0 : y1 + 1, x0 : x1 + 1]
        u = ((d - f) * (x - e) + (e - c) * (y - f)) / det
        w = ((f - b) * (x - e) + (a - e) * (y - f)) / det
        hit = (u >= 0) & (w >= 0) & (u + w <= 1)
        val = np.column_stack((u[hit], w[hit], 1 - w[hit] - u[hit])) @ np.column_stack(
            (uvs, tri[:, 2])
        )
        yy, xx = y[hit], x[hit]
        win = val[:, 2] > buf[yy, xx, 2]
        buf[yy[win], xx[win]] = val[win]
    mask = (buf[:, :, 2] < 0) | (buf[:, :, 2] > 1.54) & (
        np.indices(buf.shape[:2])[0] < 700
    ) & (np.indices(buf.shape[:2])[0] > 400)
    buf = buf[
        tuple(distance_transform_edt(mask, return_indices=True, return_distances=False))
    ]
    return buf


def mask(folder, pack, file):
    v = []
    f = []
    for l in mh(folder, pack, file).splitlines():
        if l.startswith(b"v "):
            v.append(list(map(float, l.split()[1:4])))
        if l.startswith(b"f "):
            a = [int(i.split(b"/")[0]) - 1 for i in l.split()[1:]]
            for k in range(1, len(a) - 1):
                f.append([a[0], a[k], a[k + 1]])
    v = np.array(v)
    f = np.array(f)
    f = f[(v[f, 0] > 0).all(1)]
    pts = v[f, :2]
    pts = (pts - pts.min((0, 1))) / np.ptp(pts, axis=(0, 1)) * [950, 300] + [4, 4]
    b = np.zeros((310, 960))
    for t in pts:
        (x0, y0), (x1, y1), (x2, y2) = t
        det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(det) < 1e-8:
            continue
        y, x = np.mgrid[
            int(t[:, 1].min()) : int(t[:, 1].max()) + 1,
            int(t[:, 0].min()) : int(t[:, 0].max()) + 1,
        ]
        u = ((x - x0) * (y2 - y0) - (x2 - x0) * (y - y0)) / det
        w = ((x1 - x0) * (y - y0) - (x - x0) * (y1 - y0)) / det
        hit = (u >= 0) & (w >= 0) & (u + w <= 1)
        b[y[hit], x[hit]] += 1
    return b[::-1]


def build(folder, root):
    maps = face(folder)

    def tone(k):
        pack, file = {
            "1-21": ("skins01", "young_eurasian_female_diffuse.png"),
            "1-0": ("skins01", "young_lightskinned_female_diffuse_freckles.png"),
            "2-10": ("skins02", "skin_male_african_middleage.png"),
            "2-2": ("skins02", "young_lightskinned_male_diffuse_Freckles.png"),
        }[k]
        img = np.asarray(Image.open(io.BytesIO(mh(folder, pack, file))).convert("RGB"))
        h, w = img.shape[:2]
        im = img[
            ((1 - maps[:, :, 1]) * h).astype(int), (maps[:, :, 0] * w).astype(int)
        ].astype(float)
        return im / np.median(im[690:795, 205:310], axis=(0, 1))

    def save(name, a, w, h, q=94):
        im = Image.fromarray(np.clip(a, 0, 255).astype("uint8")).resize(
            (w, h), Image.Resampling.LANCZOS
        )
        im.save(root / (name + ".jpg"), quality=q)

    for n, a in [
        ("female", 0.68 * tone("1-21") + 0.32 * tone("1-0")),
        ("male", 0.62 * tone("2-10") + 0.38 * tone("2-2")),
    ]:
        save(n, 128 * a, 550, 726, 95)
    save("depth", (gaussian_filter(maps[:, :, 2] * 100, 10) - 110) * 4, 300, 396, 97)
    for n in ["eyebrows01", "eyebrows03", "eyelashes01"]:
        raw = mask(folder, n[:-2] + "01", "mind_" + n[:-2] + "_" + n[-2:] + ".obj")
        if n.startswith("eyebrows"):
            base = gaussian_filter((np.arange(len(raw))[:, None] * raw).sum(0), 15) / (
                gaussian_filter(raw.sum(0), 15) + 0.001
            )
            y = base[None, :] + (np.linspace(0, 1, 200)[:, None] - 0.5) * 280
        else:
            raw = raw[:155]
            base = gaussian_filter(
                np.max((raw > 0) * np.arange(155)[:, None], axis=0).astype(float), 8
            )
            y = base[None, :] + (np.linspace(0, 1, 200)[:, None] - 0.94) * 77
        a = map_coordinates(raw, [y, np.broadcast_to(np.arange(960), y.shape)], order=1)
        save(n, gaussian_filter(a, 1) * 290, 680, 158, 91)

    def texture(pack, name):
        return np.asarray(
            Image.open(io.BytesIO(mh(folder, pack, name))).convert("RGBA"), float
        )

    raw = texture("hair01", "short_messy_diff.png")[:, :, 0]
    y, x = np.mgrid[0:1:490j, 0:1:540j]
    save(
        "strands",
        map_coordinates(
            raw,
            [(0.17 + 0.61 * y) * len(raw), (0.056 + 0.46 * x) * raw.shape[1]],
            order=1,
        ),
        432,
        420,
        89,
    )
    a = texture("bodyparts05", "beard2_texture-SMUDGE2.png")[:, :, 3]
    save(
        "beard",
        map_coordinates(
            a, [(0.18 + 0.48 * y) * len(a), (0.105 + 0.32 * x) * a.shape[1]], order=1
        ),
        370,
        386,
        91,
    )
    for n, f, b in [
        ("knit", "toigo_fisherman_sweater/shirt-knit.png", [0.57, 0.88, 0.117, 0.32]),
        ("wool", "toigo_wool_pants/Pants_wool.png", [0.41, 0.59, 0.12, 0.29]),
        ("cargo", "cortu_cargo_pants/cargo_pants_diff.png", [0.15, 0.82, 0.36, 0.60]),
    ]:
        im = np.asarray(
            Image.open(
                io.BytesIO(mh(folder, "shirts01" if n == "knit" else "pants01", f))
            ).convert("L"),
            float,
        )
        y, x = (np.array(b).reshape(2, 2) * np.array(im.shape)[:, None]).astype(int)
        a = im[y[0] : y[1], x[0] : x[1]]
        save(n, 128 + 40 * (a - a.mean()) / a.std(), 240, 240, 88)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--source",
        type=Path,
        default=Path.home() / ".cache" / "character-generator" / "makehuman",
    )
    ap.add_argument(
        "--download",
        action="store_true",
        help="Descarga los paquetes CC0 que falten (aprox. 470 MiB)",
    )
    args = ap.parse_args()
    args.source.mkdir(parents=True, exist_ok=True)
    sources(args.source, args.download)
    ROOT.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        build(args.source, Path(tmp))
        garment_tiles(args.source, Path(tmp))
        from mh_cloth import extract
        extract(args.source, Path(tmp), mh)
        (Path(tmp)/"sections.npz").replace(ROOT/"sections.npz")
        for p in Path(tmp).glob("*.jpg"):
            p.replace(ROOT / p.name)
    print("MakeHuman", ROOT)
