"""Bake orthographic cutouts from the exact accessory parts into one RGBA atlas."""
from collections import defaultdict
import numpy as np
from PIL import Image, ImageDraw

def project(parts, mats, back, resolution, axis=1):
    # Supersample the projected faces. Depth sorting preserves details such as buckles.
    # axis=1: vista de frente o de espalda (plano X-Z); axis=2: de arriba o de abajo (plano X-Y, la visera).
    faces=[]; colors=[]
    for key,vertices,indices in parts:
        v=np.asarray(vertices)
        tris=np.array([(p[0],p[i],p[i+1]) for p in indices for i in range(1,len(p)-1)])
        faces.append(v[tris])
        colors.extend([tuple(bytes.fromhex(mats[key][0]))]*len(tris))
    points=np.concatenate(faces)
    normal=np.cross(points[:,1]-points[:,0],points[:,2]-points[:,0])
    normal/=np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1e-10)
    normal[normal[:,axis]*back<0]*=-1
    light=np.array([-.33,.72*back,.61]) if axis==1 else np.array([-.33,.61,.72*back])
    shade=.75+.38*np.maximum(0,normal@light)
    rgb=np.clip(np.array(colors)*shade[:,None],0,255).astype('uint8')
    pixels=points[:,:,[0,2 if axis==1 else 1]]
    lo=pixels.min(axis=(0,1));hi=pixels.max(axis=(0,1))
    image=Image.new('RGBA',(resolution,resolution))
    draw=ImageDraw.Draw(image)
    xy=(pixels-lo)/(hi-lo)
    xy[:,:,1]=1-xy[:,:,1]
    xy=(xy*(resolution-1)).round().astype('int32').reshape(-1,6)
    for i in np.argsort(points[:,:,axis].mean(axis=1)*back):
        draw.polygon(xy[i].tolist(),fill=tuple(rgb[i]))
    return image,lo,hi,points.reshape(-1,3)

def visor_sheet(lo,hi,cloud,back,medium):
    """Lámina de la visera: sigue su contorno (borde de la copa a la punta) y su curva hacia abajo. Las UV son la
    misma proyección de arriba (X-Y) que la imagen, así que la lámina se pinta tal como se ve desde arriba o abajo."""
    nx,ny=(6,1) if medium else (4,1)
    vertices=[];faces=[];uv=[]
    span=(hi[0]-lo[0])
    for i in range(nx+1):
        u=(1-np.cos(np.pi*i/nx))/2
        x=lo[0]+span*u
        near=cloud[np.abs(cloud[:,0]-x)<max(.6,.07*span)]
        if not len(near):near=cloud[np.argsort(np.abs(cloud[:,0]-x))[:8]]
        y0,y1=near[:,1].min(),near[:,1].max()
        for j in range(ny+1):
            y=y0+(y1-y0)*j/ny
            k=near[np.argsort(np.abs(near[:,1]-y))[:6]]
            # cara de arriba a la altura de la tela de arriba, la de abajo a la del forro
            z=k[:,2].max() if back>0 else k[:,2].min()
            vertices.append([x,y,z]);uv.append([u,(y-lo[1])/(hi[1]-lo[1])])
    for i in range(1,nx+1):
        for j in range(1,ny+1):
            a,b,c,d=(i-1)*(ny+1)+j-1,i*(ny+1)+j-1,i*(ny+1)+j,(i-1)*(ny+1)+j
            # mismo sentido que el resto de los datos (export.py invierte las normales al crear la malla)
            faces.append([a,b,c,d] if back>0 else [d,c,b,a])
    return vertices,faces,np.array(uv)

def fitted_visor(rim, back):
    """Fit the CC0 bill to the actual five crown anchors, in centimetres."""
    # Outer edge of hats01, sampled in the OBJ's depth and height axes.
    # The cap has already been scaled. Preserve its exact piecewise-linear
    # attachment curve, even on a wide head.
    depth = [2.2906, 2.2695, 2.2671, 2.2163, 2.1629, 2.0883, 2.0085, 1.9186, 1.8013]
    height = [15.6289, 15.6221, 15.6200, 15.6016, 15.5850, 15.5497, 15.5286, 15.5154, 15.5042]
    span = np.ptp(rim[:, 0])
    vertices, faces, uv = [], [], []
    # Two intervals per crown segment. The root is a common edge and
    # the lining returns up the two sides and around the front.
    for i, step in enumerate(np.linspace(0, 4, 9)):
        x, y, z = [np.interp(step, np.arange(5), axis) for axis in rim.T]
        u = (x - rim[0, 0]) / span
        t = abs(2*u-1)
        forward = np.interp(t, np.linspace(0, 1, 9), depth)
        drop = height[0] - np.interp(t, np.linspace(0, 1, 9), height)
        edge_y = rim[2, 1] + span*(.393 + .88*(forward-depth[0]))
        edge_z = rim[2, 2] - span*(.069 + .72*drop)
        vertices.extend([[x, y, z], [.94*x+.06*rim[2,0], edge_y, edge_z]])
        uv.extend([[u, 0], [u, 1]])
        if i:
            a = 2*i
            # Both sides must use the same diagonal. Independent Blender
            # tessellation of these twisted quads can expose the lining.
            for tri in ([a-2, a, a+1], [a-2, a+1, a-1]):
                faces.append(tri if back > 0 else tri[::-1])
    if back < 0:
        for i in range(9):
            a = 2*i + 1
            vertices.append(vertices[a].copy())
            vertices[a][2] -= .018*span
            uv.append([uv[a][0], .97])
            if i:
                faces.append([a-2, 17+i, 18+i, a])
        faces.extend([[0, 18, 1], [16, 17, 26]])
    return vertices, faces, np.asarray(uv)


def bill_texture(image, color, back):
    """UV follows the curved edge, so the topstitch stays parallel to it."""
    y, x = np.indices((image.height, image.width)) / (image.width-1)
    edge = np.minimum(y, np.minimum(x, 1-x)*2.3)
    stitch = (np.abs(np.sin(148*x+59*y)) > .45)
    light = (.96 if back > 0 else .64) + .06*np.cos(5*x)
    light -= .17*np.exp(-((1-y)/.11)**2)
    for line in (.067, .127, .187):
        light += (.32*stitch-.11)*np.exp(-((edge-line)/.009)**2)
    light -= .21*(edge < .03)
    rgb = np.frombuffer(bytes.fromhex(color), dtype=np.uint8)
    return Image.fromarray(np.clip(light[..., None]*rgb, 0, 255).astype('uint8')).convert('RGBA')

def sheet(area,lo,hi,cloud,back,medium,recipe,coat=None):
    # Each patch is an open UV surface, without sides, hardware or interior.
    # Fit bands around the support to avoid floating transparent rectangles.
    if area=='visor':return visor_sheet(lo,hi,cloud,back,medium)
    nx,ny=1,1
    if area=='crown':
        nx,ny=(6,3) if recipe.get('makehuman') else (5,4) if medium else (5,3)
    if area in ('sling','return','chain') or area.startswith(('strap','yoke','neck')):ny=7 if medium else 4
    if area == 'return' and coat is not None:
        ny = 18
    # Warp low-detail supports by the same displacement as the corresponding
    # high-detail accessory at that height. The projection already handles X/Z.
    from anatomy import spine_offset
    from features import ear_offset
    size=recipe['head_scale']
    y_min,y_max=cloud[:,1].min(),cloud[:,1].max()
    uv=[];vertices=[];faces=[]
    for j in range(ny+1):
        v=np.sin(np.pi*j/(2*ny)) if area=="crown" else j/ny
        z=lo[1]+(hi[1]-lo[1])*v
        for i in range(nx+1):
            u=(1-np.cos(np.pi*i/nx))/2 if area=="crown" else i/nx
            x=lo[0]+(hi[0]-lo[0])*u
            depth=(y_min+y_max)/2
            if area=='crown':
                # Meet the opposite side at the silhouette without exposing hair.
                radius=np.sqrt(max(0,1-(2*u-1)**2))
                # Copa en cúpula (se estrecha desde la cinta hacia el botón), como una gorra. Con 1-v**4 los
                # costados subían rectos hasta la mitad y la gorra se leía como un casco.
                depth=1.5+.1*size+back*13.12*size*radius*np.sqrt(max(.0,1-v**3))
                if v==1:depth=1.5+.1*size
                x=(lo[0]+hi[0])/2+(x-(lo[0]+hi[0])/2)*1.08*np.sqrt(max(.005,1-v**2))
                if recipe.get('makehuman'):
                    from mh_finish import crown
                    angle=np.arccos(back*radius)
                    r=crown(angle,v)
                    if back>0:z=lo[1]+(hi[1]-lo[1])*v+.65*size*radius*(1-v)
                    depth=1.6+back*13.15*size*radius*r
                    x=(lo[0]+hi[0])/2+(u-.5)*(hi[0]-lo[0])*1.10*max(.02,r)
            elif area=='pack':depth=-20.6+spine_offset(125,recipe)-7*(recipe['adiposity']-1)
            elif area=='case':depth=13.45
            elif area=='body':depth=cloud[:,1].min()+3.2      # cámara: delante del pecho, dentro de su silueta
            elif area.startswith('ear'):
                anchor=ear_offset(int(area[3:]),recipe)
                depth=1.5+size*(2.63+anchor[1])
            elif ny>1:
                row=cloud[np.argsort(abs(cloud[:,2]-z))[:max(12,len(cloud)//26)]]
                depth=(row[:,1]*back).max()*back+.12*back
                if area.startswith('strap'):
                    depth=np.interp(z,[104,116,130,143,148,152],[0,8.5,17,14.17,10.1,2])
                if area.startswith('yoke'):depth=np.interp(z,[138,146,150,152],[-17,-12,-8,1])
                if area=='sling':depth=np.interp(z,[95,109,131,141,148,152],[13.5,15.9,18,16.13,12.02,4])
                if area=='return':depth=np.interp(z,[95,107,125,141,149,152],[12.4,0,-16,-14,-8,4])
                if area.startswith(('strap','yoke','sling','return')):
                    depth+=spine_offset(z,recipe)
                    if depth>0:
                        depth+=12*(recipe['chest_depth']-1)*np.exp(-((z-132)/10)**2)
                        depth+=12*(recipe['abdomen']-1)*np.exp(-((z-107)/12)**2)
                        depth+=16*(recipe['adiposity']-1)*np.exp(-((z-112)/25)**2)
                if area == 'return' and coat is not None:
                    # The visible diagonal occupies only a sliver of each alpha row.
                    # Fit that sliver against the already morphed back and shoulder.
                    centre = np.median(row[:,0])
                    near = coat[(abs(coat[:,0]-centre)<3.2) & (abs(coat[:,2]-z)<3.2)]
                    if len(near) and z > 106:
                        depth = min(depth, near[:,1].min() - .85)
            vertices.append([x,depth,z]);uv.append([u,v])
            if i and j:
                t=j*(nx+1)+i
                f=[t-nx-2,t-nx-1,t,t-1]
                faces.append(f[::-1] if back>0 else f)
    return vertices,faces,np.array(uv)

def watch_patch(parts, mats, recipe, medium, resolution):
    """Unroll the strap and bake the real dial into the same texture tile."""
    from anatomy import WRIST, ELBOW, fit_arm
    axis = WRIST-ELBOW
    axis /= np.linalg.norm(axis)
    y = np.cross(axis,[.44,.89,.04])
    y /= np.linalg.norm(y)
    x = np.cross(y,axis)
    basis = np.stack([x,y,axis])
    centre = WRIST-4.33*axis
    # Express the metal case in the wrist frame, facing the viewer.
    fitted = fit_arm(centre,recipe)
    transform = fit_arm(centre+basis,recipe)-fitted
    inverse = np.linalg.inv(transform)
    face = [(k,((np.asarray(v)-fitted)@inverse)*[1,-1,1],f)
            for k,v,f in parts if k not in ('Cuero','Pespunte')]
    dial,lo,hi,_ = project(face,mats,1,resolution)
    image = Image.new('RGBA',(resolution,resolution))
    draw = ImageDraw.Draw(image)
    colour = lambda key: tuple(bytes.fromhex(mats[key][0]))
    draw.rectangle((0,resolution//4,resolution-1,3*resolution//4),fill=colour('Cuero'))
    for row in (.29,.71):
        draw.line((0,row*resolution,resolution,row*resolution),
                  fill=colour('Pespunte'),width=max(1,resolution//55))
    # A full turn represents approximately 23 cm along the leather.
    w,h = np.rint((hi-lo)*resolution/[23,5.5]).astype(int)
    left,top = np.rint((.5+np.array([lo[0]/23,-hi[1]/5.5]))*resolution).astype(int)
    image.alpha_composite(dial.resize((w,h),Image.Resampling.LANCZOS),(int(left),int(top)))
    n = 24 if medium else 16
    u = np.linspace(0.,1.,n+1)
    t = 2*np.pi*(u-.5)
    # Slightly taper the band toward the hand. Use the same fit as the skin.
    verts,uv,faces = [],[],[]
    for v in (0.,1.):
        ring = np.stack([(4.19-.48*v)*np.sin(t),-(3.64-.57*v)*np.cos(t),
                         np.full_like(t,5.5*(v-.5))],axis=-1)
        verts.extend(fit_arm(centre+ring@basis,recipe).tolist())
        uv.extend((a,v) for a in u)
    for i in range(n):
        faces.append([i,i+1,i+n+2,i+n+1])
    return image,verts,faces,np.asarray(uv)


def make_atlas(data,mats,mode,destination,recipe):
    groups=defaultdict(list)
    result=[];mapping={}
    for entry in data:
        section=entry[0]
        # La cámara queda en 3D en todos los niveles (como los lentes): se ve de perfil y viaja al ojo en Tomar_foto.
        if section.startswith('ACC/') and not section.startswith('ACC/camera/'):groups[section].append(entry[1:])
        else:result.append(entry)
    panels = [np.asarray(v) for s,k,v,_ in result if s == '06 Abrigo' and k == 'Sarga verde petróleo']
    coat = np.concatenate(panels) if panels else None
    medium=mode=='medium'
    tile=512 if medium else 256
    slots=sum(2 if s.endswith(('/crown','/visor')) else 1 for s in groups)
    columns=5 if slots>16 else 4 if slots>4 or len(groups)>3 else 2   # 5x5 solo si los 16 casilleros no alcanzan
    atlas=Image.new('RGBA',(tile*columns,)*2)
    rim=None
    for section,parts in groups.items():
        area=section.split('/')[-1]
        views=[1,-1] if area in ('crown','visor') else [-1] if area in ('pack','return') or area.startswith('yoke') else [1]
        for back in views:
            slot=len(mapping)
            if slot>=columns**2:raise ValueError('Atlas lleno')
            x0=slot%columns*tile+5;y0=slot//columns*tile+5
            if area=='mobile':
                from smartphone import atlas_patch
                image,verts,faces,uv=atlas_patch(parts,mats,recipe,2*tile)
            elif area=='dial':
                image,verts,faces,uv=watch_patch(parts,mats,recipe,medium,2*tile)
            else:
                image,lo,hi,cloud=project(parts,mats,back,2*tile,2 if area=='visor' else 1)
                verts,faces,uv=sheet(area,lo,hi,cloud,back,medium,recipe,coat)
            if recipe.get('makehuman') and area=='crown' and back>0:
                rim=np.asarray(verts[1:6])
            if area=='visor':
                if rim is not None:
                    verts,faces,uv=fitted_visor(rim,back)
                    image=bill_texture(image,recipe.get("cap_color","243c54"),back)
                # La lámina sigue el contorno: sin huecos transparentes en sus bordes al reducir la imagen.
                pixels=np.asarray(image).copy()
                for c in range(pixels.shape[1]):
                    # por columna primero: el hueco entre la copa y la raíz de la visera toma el color de la raíz
                    col=pixels[:,c];good=np.flatnonzero(col[:,3]>127)
                    if len(good):
                        idx=good[np.abs(np.arange(len(col))[:,None]-good[None,:]).argmin(1)]
                        col[:]=col[idx]
                full=[r for r in range(len(pixels)) if (pixels[r,:,3]>127).any()]
                for r in range(len(pixels)):
                    row=pixels[r] if r in full else pixels[min(full,key=lambda f:abs(f-r))].copy()
                    good=np.flatnonzero(row[:,3]>127)
                    row[:good[0]]=row[good[0]];row[good[-1]+1:]=row[good[-1]]
                    row[:,3]=255;pixels[r]=row
                image=Image.fromarray(pixels)
            if area=='crown':
                # Wrap the opaque crown over a curved UV strip. Transparent space
                # outside the projected outline must not open a seam at the temples.
                pixels=np.asarray(image).copy()
                for row in pixels:
                    good=np.flatnonzero(row[:,3]>127)
                    if len(good):
                        row[:good[0]]=row[good[0]]
                        row[good[-1]+1:]=row[good[-1]]
                image=Image.fromarray(pixels)
            if recipe.get('makehuman') and area in ('crown','visor','pack','case','sling','return','pouch'):
                from mh_finish import tile as swatch
                grain=swatch('cap' if area in ('crown','visor') else 'cargo')
                pixels=np.asarray(image).copy()
                y,x=np.indices(pixels.shape[:2])
                light=1+.002*(grain[y%len(grain),x%grain.shape[1]]-128)
                pixels[:,:,:3]=np.clip(pixels[:,:,:3]*light[:,:,None],0,255)
                image=Image.fromarray(pixels)
            dim=tile-10
            atlas.paste(image.resize((dim,dim),Image.Resampling.LANCZOS),(x0,y0))
            key=section+('_back' if back<0 else '_front')
            coords=(uv*(dim-1)+[x0+.5,atlas.height-y0-dim+.5])/atlas.width
            mapping[key]=coords.tolist()
            result.append([key,'Atlas',verts,faces])
    atlas.save(destination)
    return result,mapping
