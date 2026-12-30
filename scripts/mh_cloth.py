"""Transfer horizontal sections of CC0 garments to the recipe's body space."""
import numpy as np
from functools import lru_cache
from scipy.ndimage import map_coordinates


def sections(obj, bottom, top, leg=False):
    """Intersect the OBJ edges with 25 planes. Keep the inner envelope
    around the torso (ignore sleeves) or the positive-X trouser leg.
    Remove gross size so that fit, sex and build still come from the recipe.
    """
    vertices, edges = [], []
    for line in obj.decode().splitlines():
        if line.startswith("v "):
            vertices.append(list(map(float, line.split()[1:4])))
        if line.startswith("f "):
            f = [int(s.split("/")[0])-1 for s in line.split()[1:]]
            edges.extend(zip(f, f[1:]+f[:1]))
    a, b = np.asarray(vertices)[np.asarray(edges)].transpose(1, 0, 2)
    theta = np.arange(48)*np.pi/24
    out = []
    for h in np.linspace(bottom, top, 25):
        use = (a[:,1] < h) != (b[:,1] < h)
        p, q = a[use], b[use]
        cut = p + (q-p)*((h-p[:,1])/(q[:,1]-p[:,1]))[:,None]
        if leg:
            cut = cut[cut[:,0] > 0]
        else:
            cut = cut[abs(cut[:,0]) < 2.05]
        xz = cut[:,[0,2]]
        center = (xz.min(0)+xz.max(0))/2
        points = (xz-center)/np.maximum(.1, np.ptp(xz, axis=0)/2)
        angles = np.arctan2(points[:,0], points[:,1])
        radius = np.minimum(1.2, np.linalg.norm(points,axis=1))
        profile = np.interp(theta, angles, radius, period=2*np.pi)
        # Symmetrise dress form noise without mirrored leg folds.
        if not leg:
            profile = (profile+np.roll(profile[::-1],1))/2
        out.append(np.clip(profile-np.median(profile), -.12, .12))
    return np.array(out)


def extract(folder, root, mh):
    shapes = {}
    for name, pack, path, low, high, leg in [
        ("tee","shirts01","t_shirt_basic_tucked.obj",2.25,5.45,False),
        ("knit","shirts01","sweater_fisherman.obj",1.4,5.45,False),
        ("cargo","pants01","cargo_pants.obj",-7.6,-1.45,True),
        ("jeans","pants01","jean_shorts.obj",-.75,.75,False),
    ]:
        shapes[name] = sections(mh(folder, pack, path), low, high, leg)
    np.savez(root/"sections.npz", **shapes)


@lru_cache(None)
def profile(name):
    from mh_finish import ROOT
    with np.load(ROOT/"sections.npz") as shapes:
        return shapes[name]


def drape(name, t, z, start, end):
    """Bilinear interpolation, wrapped only along the circumference."""
    u, v = np.broadcast_arrays((t/(2*np.pi))%1, np.clip((z-start)/(end-start),0,1))
    a = profile(name)
    result = map_coordinates(a, [v.ravel()*(len(a)-1),u.ravel()*a.shape[1]],
                             order=1,mode="grid-wrap")
    return result.reshape(u.shape)
