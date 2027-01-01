"""Static NPC eyes in design centimetres. The atlas uses linear RGB, bottom row first."""
import numpy as np


def margins(u):
    """Inner to outer corner, shared by the mesh and the painted lid shadows."""
    width = np.maximum(0., 1-u*u)**.73
    mid = .075*u-.036*u*u
    return mid-.34*width, mid+(.47-.068*u)*width


def panel(side):
    # Narrow, asymmetric almond. The corners have finite thickness to avoid zero-area faces.
    u = np.linspace(-.999, .999, 19)[None, :]
    f = np.linspace(0., 1., 5)[:, None]
    bottom, top = margins(u)
    z = bottom + (top-bottom)*f
    x = np.broadcast_to(3.12+1.44*u, z.shape)
    return side*x, z


def coordinates():
    # Same orientation in both eyes, so a reflection is on the same side of both pupils.
    result = []
    for side in (-1, 1):
        x, z = panel(side)
        result.append(np.stack((x-3.12*side, z), -1).reshape(-1, 2))
    return np.concatenate(result)


def eye_colour(x, z, side, rgb, iris_size, pupil_size):
    """Analytic iris, upper-lid shade and tear line. No photo or second material."""
    x, z, side = np.broadcast_arrays(x, z, side)
    u = np.clip(x*side/1.44, -1., 1.)
    bottom, top = margins(u)
    dx, dz = x+.055*side, z-.058
    radius = np.hypot(dx, dz)
    angle = np.arctan2(dz, dx)
    r = radius/(.585*iris_size)
    def ramp(a):
        t = np.clip(a, 0, 1)
        return t*t*(3-2*t)
    def mix(a, b, amount):
        return a+(b-a)*amount[..., None]
    sclera = np.array([.73,.69,.63])*(1-.26*u*u)[...,None]
    sclera = mix(sclera, [.42,.175,.13], ramp((-u-.67)/.31))
    fibres = .11*np.sin(29*angle+2*r)+.07*np.cos(53*angle-r)
    fibres += .12*np.sin(52*angle+3*r)+.09*np.cos(97*angle-2*r)
    light = np.clip(1.58-1.5*dz+.18*np.sin(r*15)+fibres, .45, 2.2)
    iris = np.array(rgb)*light[...,None]
    iris = mix(iris, [.018,.012,.011], ramp((r-.78)/.19))
    iris = mix(iris, [.004,.003,.005], ramp((.25*pupil_size-radius)/.035))
    colour = mix(iris, sclera, ramp((r-.96)/.085))
    colour *= (.46+.54*ramp((top-z)/.29))[...,None]
    colour = mix(colour, [.035,.016,.012], .93*ramp(1-(top-z)/.092))
    colour = mix(colour, [.42,.21,.16], .46*ramp(1-(z-bottom)/.058))
    glint = np.exp(-((dx-.175)**2+(dz-.145)**2)/.0065)
    glint += .43*np.exp(-((dx+.16)**2+(dz+.14)**2)/.0027)
    return mix(colour, [.98,.96,.89], .65*glint)


def layout(size):
    # One narrow strip. Leave four pixels outside each side for mip filtering.
    height = max(40, size//16)
    width = 2*height
    scale = (width-8)/2.88
    xy = coordinates()
    centres = np.where(np.arange(len(xy)) < len(xy)//2, .5, 1.5)*width
    uv = (xy*scale + np.column_stack((centres, np.full(len(xy), size-height/2))))/size
    return height, width, scale, uv


def paint(pixels, size, settings):
    h, w, scale, _ = layout(size)
    y,x = np.mgrid[:h,:w]
    for i,side in enumerate((-1,1)):
        pixels.reshape(size,size,4)[-h:,i*w:(i+1)*w,:3] = eye_colour(
            (x+.5-w/2)/scale, (y+.5-h/2)/scale, side, *settings)


def lid_shading(x, z, panel_xyz):
    """Linear-light skin tints relative to the actual post-morph lid margins."""
    lower, upper = panel_xyz[0], panel_xyz[-1]
    mid = (lower[0,0]+lower[-1,0])/2
    radius = abs(lower[-1,0]-mid)
    t = (x-mid)/radius*np.sign(mid)
    a = np.argsort(lower[:,0])
    above = (z-np.interp(x, upper[a,0],upper[a,2]))/radius
    below = (np.interp(x, lower[a,0],lower[a,2])-z)/radius
    fade = np.clip((1.12-abs(t))/.26,0,1)
    def band(d, at, width):
        return fade*np.exp(-((d-at)/width)**2)
    lid = .72*band(above,0,.068)+.26*band(above,.035,.15)
    fold = .36*band(above,.20+.04*(1-t*t),.057)
    rim = .31*band(below,.0,.066)+.15*band(below,.21,.062)
    lift = .13*band(above,.133,.057)+.12*band(below,.11,.065)
    shadow = (lid+fold+rim)[...,None]
    return np.clip(1-shadow*[.83,1.,.91]+lift[...,None], .09, 1.16)


def shade_skin(atlas, xyz, uv, triangles, eyes):
    """Rasterise in the final atlas, using X/Z in the generator's rest frame."""
    size = atlas.shape[0]
    uv = uv*size-.5
    for panel_xyz in eyes.reshape(2,5,19,3):
        centre = panel_xyz.mean(axis=(0,1))
        span = np.ptp(panel_xyz[:,:,0])
        close = (np.abs(xyz-centre) < span*np.array([.78,.70,.6])).all(axis=1)
        for ids in triangles[close[triangles].any(axis=1)]:
            pts = uv[ids]
            x0,y0 = np.maximum(np.floor(pts.min(0)).astype(int),0)
            x1,y1 = np.minimum(np.ceil(pts.max(0)).astype(int),size-1)
            (ax,ay),(bx,by),(cx,cy) = pts
            det = (by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
            if abs(det)<1e-9:
                continue
            v,u = np.mgrid[y0:y1+1,x0:x1+1]
            a = ((by-cy)*(u-cx)+(cx-bx)*(v-cy))/det
            b = ((cy-ay)*(u-cx)+(ax-cx)*(v-cy))/det
            ok = (a>=0)&(b>=0)&(a+b<=1)
            if not ok.any():
                continue
            weights = np.column_stack((a[ok],b[ok],1-a[ok]-b[ok]))
            x,_,z = (weights@xyz[ids]).T
            atlas[v[ok],u[ok],:3] *= lid_shading(x,z,panel_xyz)


def opening(side, recipe):
    """The rest control lowers the upper rim, leaving the globe unchanged."""
    x, z = panel(side)
    smile = recipe.get("smile", 0.)
    asym = .018 * side * (1 if recipe["seed"] % 2 else -1)
    closure = recipe.get("lid_rest", .20) - .20 + asym
    return x, (z - closure * (z-z[0])) * (1-.31*smile) - .073*smile


def cornea():
    """Depth above the reduced socket, in units of stature. Sink the rim."""
    x, z = coordinates().T
    edge = np.sin(np.linspace(0, np.pi, 5))[:, None]
    taper = np.tile(edge * (1-np.linspace(-1, 1, 19)**2), (2, 1)).ravel()
    return .00072 + taper*(.00033 + .00031*np.exp(-(x*x+z*z)/.40))


def poses(points):
    """Slide interior samples along the cap. Fix the canthi during gaze shifts."""
    p = points.reshape(2, 5, 19, 3)
    closed = .69*p[:, :1] + .31*p[:, -1:]
    blink = np.broadcast_to(closed, p.shape).copy()
    # The skin under the aperture is continuous. Hide the closed edge behind it.
    blink[..., 1] += .003
    yield "blink", blink.reshape(points.shape)
    u = np.linspace(-1, 1, 19)
    for name, direction in (("lookLeft", -1), ("lookRight", 1)):
        moved = p.copy()
        for eye, dest in zip(p, moved):
            sign = np.sign(eye[0,-1,0]-eye[0,0,0])
            for i, row in enumerate(eye):
                shift = direction * sign * .19 * (1-u*u) * np.sin(i*np.pi/4)
                for j in range(3):
                    dest[i,:,j] = np.interp(u+shift, u, row[:,j])
        yield name, moved.reshape(points.shape)


def closed_lashes(points, uv, panels):
    """Move only the lash ribbons, which occupy their own tile above the brows."""
    from groom import LASH
    u0, v0, u1, v1 = LASH
    u, v = uv.T
    lash = (u > u0) & (u < u1) & (1-v > v0) & (1-v < v1)
    out = points.copy()
    for eye in panels.reshape(2, 5, 19, 3):
        keep = lash & (points[:, 0]*eye[2,9,0] > 0)
        # Use the card parameter, since the tips flare away from their roots.
        t = (u[keep]-u0-.004)/(u1-u0-.008)
        col = np.clip(np.rint(t*18).astype(int), 0, 18)
        out[keep] += .69*(eye[0,col]-eye[-1,col])
    return out
