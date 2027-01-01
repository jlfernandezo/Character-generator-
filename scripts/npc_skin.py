"""Facial skin for the optional SMS2 portrait bake. Only NumPy is required in Blender."""
import numpy as np


def samples(size, xyz, uv, triangles):
    """Map each covered texel once to a point on the reduced rest mesh."""
    uv = uv*size-.5
    indices, points = [], []
    for ids in triangles:
        p = uv[ids]
        x0,y0 = np.maximum(np.floor(p.min(0)).astype(int),0)
        x1,y1 = np.minimum(np.ceil(p.max(0)).astype(int),size-1)
        (ax,ay),(bx,by),(cx,cy) = p
        det = (by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
        if abs(det)<1e-9:
            continue
        y,x = np.mgrid[y0:y1+1,x0:x1+1]
        a = ((by-cy)*(x-cx)+(cx-bx)*(y-cy))/det
        b = ((cy-ay)*(x-cx)+(ax-cx)*(y-cy))/det
        ok = (a>=0)&(b>=0)&(a+b<=1)
        if ok.any():
            indices.append(y[ok]*size+x[ok])
            weights = np.column_stack((a[ok], b[ok], 1-a[ok]-b[ok]))
            points.append(weights@xyz[ids])
    if not indices:
        return np.empty(0,int), np.empty((0,3))
    pixels, first = np.unique(np.concatenate(indices), return_index=True)
    return pixels, np.concatenate(points)[first]


def skin_fields(points, seed):
    """Rest coordinates in units of half the pupil distance. +Y points to the nape."""
    x,y,z = points.T
    u = abs(x)
    def zone(cx,cz,w,h):
        return np.exp(-((u-cx)/w)**2-((z-cz)/h)**2)
    # Fixed noise in face space, so islands and the two sides of the nose agree.
    rng = np.random.default_rng(seed)
    def grain(scale):
        q = points*scale
        ij = np.floor(q).astype(int)
        f = q-ij
        f *= f*(3-2*f)
        table = rng.normal(size=65536)
        value = np.zeros(len(x))
        for offset in np.ndindex(2,2,2):
            i,j,k = (ij+offset).T
            value += table[(i*73+j*1301+k*7177)%len(table)]*np.prod(np.where(offset,f,1-f),axis=1)
        return value

    forehead = zone(0,1.12,1.45,.87)
    cheek = zone(1.31,-.91,.70,.54)
    nose = zone(0,-.62,.45,.76)
    wing = zone(.38,-1.20,.25,.25)
    chin = zone(0,-2.95,.71,.38)
    orbit = zone(.98,.12,.65,.34)
    trough = zone(.97,-.27+.21*(u-1.)**2,.52,.137)
    # Fade into the original bake at the ears, scalp and neck.
    mask = np.clip((1.86-y)/.94,0,1)*np.clip((z+3.56)/.56,0,1)
    mask *= np.clip((2.47-z)/.63,0,1)
    mask = mask*mask*(3-2*mask)
    warm, mottling, fine = grain(4.), grain(12.), grain(41.)
    pores = np.clip(-fine-.42,0,1.6)*(.38+.49*nose+.47*cheek)
    freckles = np.clip(-grain(23.)-1.19,0,.90)*(cheek+.43*nose)
    tone = 1+.030*mottling+.038*fine-.068*pores-.53*freckles
    rgb = np.repeat(tone[:,None],3,axis=1)
    def tint(area, amount):
        rgb[:] *= 1+area[:,None]*np.array(amount)
    tint(forehead,(.012,-.022,-.044))
    tint(warm,(.008,-.025,-.021))
    tint(cheek,(.036,-.133,-.092))
    tint(nose,(.018,-.067,-.078))
    tint(wing,(.0,-.18,-.143))
    tint(orbit,(-.25,-.32,-.29))
    tint(trough,(-.135,-.18,-.11))
    tint(zone(1.84,.56,.55,.70),(-.12,-.09,-.05))
    tint(zone(.87,-2.09,.17,.18),(-.18,-.23,-.20))
    tint(zone(.0,-1.40,.46,.14),(-.23,-.29,-.24))
    tint(zone(.0,-2.53,.54,.15),(-.22,-.26,-.24))
    # Low contrast only. The lighting must still be free to move in the game.
    fold = zone(.49-.38*(z+1.23),-1.70,.09,.42)
    tint(fold,(-.072,-.096,-.089))
    rough = .58-.104*forehead-.145*nose-.06*chin+.041*cheek+.071*pores
    rough += .052*mottling+.046*fine
    return mask, rgb, np.clip(rough,.34,.76), pores


def finish(size, xyz, uv, triangles, eyes, albedo, normal, rough, base, seed):
    index, positions = samples(size, xyz, uv, triangles)
    if not len(index):
        return
    centres = eyes.reshape(2,-1,3).mean(axis=1)
    unit = np.linalg.norm(centres[0]-centres[1])*.5
    points = (positions-centres.mean(0))/unit
    weight, pigment, matte, pores = skin_fields(points, seed)
    # Keep a little of the low mesh's baked colour, including its local contact shading.
    amount = .81*weight[:,None]
    # Blender exposes byte-backed colour images in sRGB, unlike float buffers.
    linear = np.clip(np.asarray(base)*pigment, 0, 1)
    target = np.where(linear <= .0031308, 12.92*linear, 1.055*linear**(1/2.4)-.055)
    albedo[index,:3] += amount*(target-albedo[index,:3])
    rough[index] += weight*(matte-rough[index])
    # Differentiate relief in tangent texture space. Never sample across an island cut.
    height = np.full(size*size,np.nan,np.float32)
    # Secondary relief survives even when the glossy part of the upper
    # cheek falls into the projection exclusion zone around the lids.
    x, _, z = points.T
    u = np.abs(x)
    trough = np.exp(-((u-.96)/.52)**4 - ((z+.29-.19*(u-1)**2)/.083)**2)
    sulcus = np.exp(-((u-.52+.36*(z+1.23))/.079)**2 - ((z+1.61)/.4)**2)
    height[index] = pores + .9*trough + .76*sulcus
    slopes = []
    for delta in (1,size):
        a = height[np.maximum(index-delta,0)]
        b = height[np.minimum(index+delta,size*size-1)]
        # Use a one-sided derivative at island edges.
        slope = np.where(np.isnan(b), height[index], b) - np.where(np.isnan(a), height[index], a)
        if delta == 1:
            slope[(index%size == 0) | (index%size == size-1)] = 0
        slopes.append(slope)
    n = normal[index,:3]*2-1
    n[:,:2] *= 1-.84*weight[:,None]
    n[:,:2] += np.column_stack(slopes)*weight[:,None]*.095
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True),1e-8)
    normal[index,:3] = .5+.5*n

    return index


def extend(size, index, *maps):
    """Match the two-pixel margin reserved during UV packing for bilinear filtering."""
    if index is None:
        return
    owner = np.full((size, size), -1, int)
    owner.flat[index] = index
    for _ in range(2):
        padded = np.pad(owner, 1, constant_values=-1)
        for dy, dx in ((1,0),(1,2),(0,1),(2,1),(0,0),(0,2),(2,0),(2,2)):
            source = padded[dy:dy+size, dx:dx+size]
            take = (owner < 0) & (source >= 0)
            owner[take] = source[take]
    dest = np.flatnonzero(owner >= 0)
    dest = dest[owner.flat[dest] != dest]
    for layer in maps:
        layer[dest] = layer[owner.flat[dest]]
