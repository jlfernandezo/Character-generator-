"""Accessory meshes in cm. Separate projection groups keep straps and hardware aligned."""
import numpy as np
import geometry as geo
from geometry import ball, tube, line, rot, mat, xyz, grid, polar, path
from numpy import sin,cos,pi,linspace as L, array as A

def circle(k,center,u,v,r):
    t=L(0,2*pi,36)[:,None]
    tube(k,A(center)+A(u)*cos(t)+A(v)*sin(t),r,n=8)

def shade(hexa,f):
    """Mismo tono, más claro (f>1, hacia el blanco) o más oscuro (f<1)."""
    c=np.array([int(hexa[i:i+2],16) for i in (0,2,4)],float)
    c=c*f if f<=1 else c+(255-c)*(f-1)
    return ''.join('%02x'%int(round(min(255,max(0,v)))) for v in c)

def make(recipe):
    female=recipe['sex']=='female'
    def group(item,bone,area):
        geo.part('ACC/'+item+'/'+bone+'/'+area)
    # Colores por receta (por omisión, los de siempre: mochila y gorra índigo, cartera burdeos, bolso salvia).
    pack=recipe.get('backpack_color','243c54')
    navy=mat('Lona índigo',pack,.7,0,.27)
    trim=mat('Cinta azul','47657c' if pack=='243c54' else shade(pack,1.25),.71,0,.2)
    ink=mat('Tinta','152131' if pack=='243c54' else shade(pack,.55),.55)
    hat=recipe.get('cap_color','243c54')
    hat_main=mat('Gorra',hat,.7,0,.27)
    hat_trim=mat('Gorra · costura','47657c' if hat=='243c54' else shade(hat,1.25),.71,0,.2)
    hat_ink=mat('Gorra · ribete','152131' if hat=='243c54' else shade(hat,.55),.55)
    ecru=mat('Marfil','f8dfae',.68)
    saddle=mat('Suela','ac6234',.52,0,.18)
    bag=recipe.get('purse_color','762f38')
    wine=mat('Burdeos',bag,.45,0,.13)
    piping=mat('Ribete granate','a34c45' if bag=='762f38' else shade(bag,1.3),.5)
    brass=mat('Oro pulido','efb557',.24,.74)
    stud=mat('Perla','f9e7ce',.26,.12)
    mint=mat('Salvia',recipe.get('bag_color','508276'),.84,0,.23)
    steel=mat('Aluminio','81909b',.31,.62)
    glass=mat('Cristal','172539',.17,.38)
    def box(k,c,r,q=.32,m=geo.I):
        ball(k,c,r,m,n=32,h=21,q=q)
    if recipe['cap']:
        group('cap','Head','crown')
        # Six panels with a raised seam, top button and curved bill.
        rx=8.99*recipe['face']; ry=11.3
        def crown(t,a,off=0):
            z=171.18+10.36*sin(a)+.48*cos(t)
            r=cos(a)**.74
            return xyz(-1+(rx+off)*r*sin(t),2.75+(ry+off)*r*cos(t),z)
        grid(hat_main,crown(polar(64)[None,:],L(0,1.569,25)[:,None]),True,True,True)
        for t in polar(6):
            tube(hat_trim,crown(t,L(0,1.54,24),.045),.082,n=6)
        tube(hat_ink,crown(L(0,2*pi,69),0),.22,n=8)
        ball(hat_trim,[-1,2.75,181.53],[.81,.81,.48])
        if recipe.get('cap_badge',True):
         # Emblema bordado en el frente (cap_badge=false: gorra lisa, sin nada que parezca una marca).
         ball(ecru,[-1,13.52,175.2],[2.21,.31,1.98],rot(-16,0,0))
         line(hat_main,[[-2.45,13.97,174.7],[-1.23,13.88,175.99],[-.51,13.9,175.25],[.33,13.96,174.76]],.2)
        # Visera en su propio grupo: en el detalle bajo y medio el atlas la convierte en una lámina propia (vista
        # de arriba y de abajo). Dentro de la copa no quedaba: la copa del atlas es una cáscara que no sale hacia
        # adelante, y la gorra se leía como un casco. Curvada hacia abajo a los lados, como una visera de jockey.
        group('cap','Head','visor')
        u=L(-1,1,39)[None,:];v=L(0,1,9)[:,None]
        visor=xyz(-1+u*8.12,7.4+5*(1-u*u)+v*(2.1+5.6*(1-u*u)**.59),171.91-2.9*u*u-2.2*v)
        if recipe.get('makehuman'):
            edge=np.interp(abs(u),L(0,1,7),[2.291,2.270,2.221,2.163,2.079,1.919,1.704])
            visor[:,:,1]=(1-v)*(12.4-5*u*u)+v*(12+(edge-1.66)*11)
        for dz,k,flip in [(0,hat_main,False),(-.39,hat_ink,True)]:
            grid(k,visor+[0,0,dz],False,False,flip)
        tube(hat_trim,visor[-1]-[0,0,.18],.23,n=9)
        for side in [0,-1]:tube(hat_trim,visor[:,side]-[0,0,.18],.22,n=8)
    if recipe['backpack']:
        group('backpack','UpperChest','pack')
        box(navy,[-1,-20,121],[15.45,6.7,21.5],.46)
        box(ink,[-1,-20.18,104.3],[15.36,6.76,5.3],.42)
        box(trim,[-1,-26.46,116.5],[12.87,2.98,10.51],.39)
        box(saddle,[-1,-29.25,121.2],[12.73,.58,2.63],.34)
        box(ink,[-1,-29.87,120.02],[11.51,.13,.18])
        box(brass,[-9,-30.06,118.9],[.46,.13,1.06])
        box(saddle,[-1,-26.63,132.16],[2.54,.32,2.23],.38)
        for s in [-1,1]:
            line(ecru,[[-1+1.63*s,-27,131.58],[-1,-27,133.36],[-1-1.63*s,-27,131.58]],.15)
        line(ink,[[-5,-16,141],[-4,-16,145],[2,-16,145],[3,-16,141]],1.15,.46,ref=[0,1,0])
        for s in [-1,1]:
            group('backpack','UpperChest','strap'+str(s))
            x=s*(.91 if female else 1)
            guide=[[10*x,-17,138],[13*x,-10,147.6],[13.56*x,-2,150.8+s*.5],[13.41*x,6,149.28+s*.54],
                   [13.24*x,12.71,142.1],[13.6*x,14.15+female*1.7,133.62],[15.2*x,12.36,125.6],
                   [18.73*x,6.64,118.55],[19*x,-5.2,113.64],[13*x,-17,107]]
            for area,curve in [('strap',guide[2:]),('yoke',guide[:3])]:
                group('backpack','UpperChest',area+str(s))
                line(navy,curve,[2.67,2.81,2.52,1.87,1.63] if area=='strap' else 2.71,.72,n=16,h=53 if area=='strap' else 16,ref=[1,0,0],q=.46)
            group('backpack','UpperChest','strap'+str(s))
            for d in [-1,1]:
                pts=path(guide[2:],63)+xyz(d*L(2.27,1.47,63),0,.11)
                tube(trim,pts,.146,n=6)
            box(saddle,[14.03*x,14.49+.92*female,130.3],[2.52,.68,2.33],.36,rot(0,-s*10,0))
            box(brass,[14.04*x,15.18+.92*female,130.2],[2.55,.22,.53])
    if recipe['purse']:
        group('purse','Hips','case')
        box(wine,[19.73,9.87,89.2],[11.28,4.54,8.56],.44)
        box(piping,[19.73,14.03,92.03],[11.01,.95,5.14],.48)
        box(wine,[19.73,14.69,92.36],[10.61,.57,4.99],.45)
        box(brass,[19.73,15.46,89.16],[2.08,.33,1.36])
        box(wine,[19.73,15.81,89.16],[1.17,.2,.44])
        for x in [10.15,29.2]:circle(brass,[x,10.5,97.42],[.98,0,0],[0,0,1.14],.25)
        group('purse','Chest','sling')
        guide=[[-12,2,151.7],[-11,10,148.1],[-6.5,14.1,140],[1,16.32+female*1.24,130],[7.5,14.72,118],[12.43,13,106],[10.3,10.6,97.69]]
        line(wine,guide,1.17,.36,n=12,h=66,q=.45,ref=[1,0,0])
        line(piping,A(guide)+[.64,.27,0],.09,n=6,h=60)
        group('purse','Chest','return')
        line(wine,[[-12,1,150],[-11,-9,144],[-4,-15,133],[6,-15,122],[19,-9,111],[27,1,104],[29,10.5,97.6]],1.06,.34,h=48,ref=[1,0,0],q=.46)
    if recipe['bag']:
        group('bag','RightHand','tote')
        x=-49
        box(mint,[x,6.39,58],[12.42,4.36,14],.29)
        box(ecru,[x,6.39,70.48],[12.57,4.4,1.62],.3)
        for s in [-1,1]:
            line(saddle,[[x-7.21,6.4+s*4.23,68.11],[x-6,6.4+s*3.51,78.66],[x-2,6.4+s*.41,84.4],
                         [x+2,6.4+s*.41,84.4],[x+6,6.4+s*3.51,78.66],[x+7.21,6.4+s*4.23,68.11]],.58,.32,ref=[1,0,0],h=48)
            if recipe.get('bag_badge',True):
                # Círculo con una V a cada lado (bag_badge=false: bolso liso, sin nada que parezca una marca).
                ball(ecru,[x,6.4+s*4.31,57.6],[5.84,.26,5.84])
                for d in [-1,1]:
                    ball(mint,[x+1.65*d,6.4+s*4.6,57.67],[1.23,.15,3.24],rot(0,d*29,0))
    if recipe['phone']:
        group('phone','LeftHand','mobile')
        from smartphone import build
        build(recipe)
    if recipe['jewelry']:
        for s in [-1,1]:
            group('jewelry','Head','ear'+str(s))
            x=-1+s*7.53*recipe['face']
            ball(brass,[x,3.72,163.91],[.45,.45,.53])
            circle(brass,[x,3.64,162.48],[1.06,0,0],[0,0,1.32],.154)
            ball(stud,[x,3.76,161.07],[.51,.48,.61])
        group('jewelry','UpperChest','chain')
        y=13.31+female*1.82
        line(brass,[[-5.26,6.4,150.17],[-4.2,9.54,146.13],[-2.62,12.41+.7*female,142.94],[0,y,139.54],[2.62,12.41+.7*female,142.94],[4.2,9.54,146.13],[5.26,6.4,150.17]],.136,n=8,h=58)
        ball(brass,[0,y+.42,138.41],[1.19,.39,1.36])
        ball(stud,[0,y+.76,138.41],[.75,.17,.86])
    if recipe.get('camera'):
        camera(recipe)
    geo.part('00')


def camera(recipe):
    """Cámara réflex (DSLR) de gama media colgada al cuello, sin marca.

    Cuerpo de ~14 x 10,5 x 7,7 cm con empuñadura de goma a la derecha de quien la usa (-X), joroba del pentaprisma con
    zapata, dial de modos, disparador, pantalla y visor atrás, y un objetivo 18-55 mm de ~6,8 cm de diámetro con anillos
    de zoom y de enfoque estriados. Cuelga de una correa de 3,5 cm que da la vuelta al cuello sobre la ropa; el peso del
    objetivo la inclina 25 grados hacia abajo y apoya el borde de atrás sobre el abdomen. La cámara va en su propio hueso
    (Camera, hijo de UpperChest) para que el gesto de fotografiar la lleve al ojo; la correa pasa del pecho a ese hueso
    cerca de los ojales."""
    body = mat('Policarbonato negro', '1d1e21', .46, 0, .22)
    rubber = mat('Goma texturada', '151618', .82, 0, .5)
    metal = mat('Metal oscuro', '3b3e43', .34, .65)
    lens_glass = mat('Lente', '101626', .06, .25)
    screen = mat('Pantalla apagada', '0c0e12', .12, .1)
    strap = mat('Correa', '1b1c20', .72, 0, .35)
    accent = mat('Ribete de la correa', '5c6066', .55)
    # superficies medidas: la ropa del torso (o la piel) por delante
    cloth = [np.concatenate(v[0]) for (s_, k_), v in geo.meshes.items()
             if s_[:2] in ('04', '05', '06') and s_ != '06 Bufanda' and v[0]]
    cloth = np.concatenate(cloth)

    def front(x, z, near=2.0):
        sel = (abs(cloth[:, 0]-x) < near) & (abs(cloth[:, 2]-z) < near)
        return float(cloth[sel, 1].max()) if sel.any() else 13.0

    # ---- la cámara en sus ejes: X ancho, Y hacia el objetivo, Z arriba; origen en el centro del cuerpo
    tilt = rot(-25, 0, 0)
    local = A([[x, y, z] for x in (-7, 7) for y in (-3.3, -2.2) for z in (-3.9, 4.6)])
    zc = 117.0
    rear = (local@tilt.T)[:, 1].min()
    yc = max(front(x, zc+z, 2.5) for x in (-5, 0, 5) for z in (-5, -2, 1)) + .35 - rear
    origin = A([0.0, yc, zc])
    geo.part('ACC/camera/Camera/body', origin, tilt)
    geo.CAMERA.update(origin=origin.tolist(), tilt=tilt.tolist())

    def box(k, c, r, q=.32, m=geo.I, n=24, h=13):
        ball(k, c, r, m, n=n, h=h, q=q)

    def revolve(k, ys, rs, x0=.6, z0=-.2, ridges=0, depth=.06, n=48):
        """Sólido de revolución alrededor del eje del objetivo (paralelo a Y)."""
        t = polar(n)[None, :]
        y = A(ys, float)[:, None]
        r = A(rs, float)[:, None] + (depth*np.sign(sin(ridges*t)) if ridges else 0)
        grid(k, xyz(x0+r*sin(t), y+0*t, z0+r*cos(t)), True, False, False)

    box(body, [.3, 0, 0], [6.25, 2.2, 3.9], .3, n=32, h=21)                      # cuerpo
    box(rubber, [-4.9, 1.9, -.35], [1.75, 2.25, 3.7], .55, n=32, h=21)           # empuñadura
    box(rubber, [-4.9, -2.05, -.5], [1.6, .35, 3.0], .4)                         # apoyo del pulgar
    box(body, [.3, -.35, 4.55], [2.55, 1.95, 1.35], .38)                         # pentaprisma
    box(metal, [.3, -.35, 5.95], [1.0, .95, .14], .2)                            # zapata
    box(body, [-4.6, -.2, 4.05], [2.0, 1.6, .5], .35)                            # hombro del lado del disparador
    ball(body, [3.95, -.55, 4.35], [1.45, 1.45, .48], n=24, h=8, q=.25)           # dial de modos
    t = polar(36)[None, :]
    dz = L(-.42, .42, 3)[:, None]
    knurl = 1.5+.07*np.sign(sin(18*t))                                            # dial estriado
    grid(rubber, xyz(3.95+knurl*sin(t), -.55+knurl*cos(t), 4.35+dz+0*t), True, False, False)
    ball(metal, [-4.75, 2.55, 3.55], [.62, .62, .26], n=16, h=6, q=.3)            # disparador
    ball(body, [-4.75, 2.55, 3.3], [.85, .85, .2], n=16, h=6, q=.3)
    box(rubber, [-4.3, 2.0, 2.7], [1.1, .3, .3], .4)                             # dial de control
    box(screen, [.7, -2.33, -.55], [3.85, .12, 2.65], .2)                        # pantalla
    box(rubber, [.3, -2.75, 4.05], [1.55, .55, .95], .35)                        # visor
    box(lens_glass, [.3, -3.27, 4.05], [.85, .06, .6], .25)
    for sx in (-1, 1):                                                           # ojales de la correa
        circle(metal, [sx*6.62, -.75, 3.05], [0, .55, 0], [0, 0, .55], .13)
    # objetivo 18-55: bayoneta, cuerpo, anillo de zoom, cuerpo, anillo de enfoque, frente
    revolve(metal, [2.15, 2.35, 2.55], [3.0, 3.05, 3.0])
    revolve(body, [2.55, 3.0, 3.6, 4.0], [3.15, 3.25, 3.3, 3.3])
    revolve(rubber, L(4.0, 6.6, 6), [3.42]*6, ridges=30, depth=.07, n=120)
    revolve(body, [6.6, 7.2, 7.8], [3.3, 3.28, 3.3])
    revolve(rubber, L(7.8, 8.8, 4), [3.38]*4, ridges=40, depth=.05, n=160)
    revolve(body, [8.8, 9.3, 9.55, 9.6, 9.6], [3.4, 3.42, 3.4, 3.1, 2.75])
    revolve(metal, [9.6, 9.62], [2.75, 2.6])
    t = polar(48)[None, :]
    u = L(0, 1, 6)[:, None]
    dome = 2.6*np.sqrt(1-u**2)                                                   # cristal frontal algo abombado
    grid(lens_glass, xyz(.6+dome*sin(t), 9.3+.35*u+0*t, -.2+dome*cos(t)), True, False, True)

    # ---- correa: de cada ojal sube por el pecho, pasa junto al cuello y se cruza por detrás
    geo.part('00')
    lug = {sx: origin+tilt@A([sx*6.62, -.75, 3.05]) for sx in (-1, 1)}
    neck = [np.concatenate(v[0]) for (s_, k_), v in geo.meshes.items() if s_[:2] in ('04', '05', '06') and v[0]]
    neck = np.concatenate(neck)
    neck = neck[(neck[:, 2] > 144) & (neck[:, 2] < 156) & (np.hypot(neck[:, 0], neck[:, 1]-.6) < 11.5)]   # cuello y su ropa, no los hombros

    def reach(a, z):
        sel = (abs(neck[:, 2]-z) < 1.5) & (abs(np.angle(np.exp(1j*(np.arctan2(neck[:, 0], neck[:, 1]-.6)-a)))) < .2)
        return float(np.hypot(neck[sel, 0], neck[sel, 1]-.6).max()) if sel.any() else 8.0

    for sx in (-1, 1):
        geo.part('ACC/camera/UpperChest/neck'+str(int(sx)))
        pts = [lug[sx]+A([sx*.25, 0, .6])]
        for z, x in ((125, 8.2), (133, 9.0), (140, 9.2)):
            pts.append(A([sx*x, front(sx*x, z, 1.6)+.45, z]))
        for a, z in ((.95, 147.5), (1.45, 150.6), (2.2, 151.4), (2.9, 150.6), (3.1416, 150.3)):
            rr = reach(sx*a, z)+.6
            pts.append(A([sx*rr*sin(a), .6+rr*cos(a), z]))
        line(strap, pts, .2, 1.75, n=8, h=46, ref=[0, 1, 0], q=.35)
        edge = path(pts, 46)
        for side in (-1, 1):
            d = np.gradient(edge, axis=0)
            b = np.cross(d, [0, 1, 0])
            b /= np.maximum(np.linalg.norm(b, axis=1, keepdims=True), 1e-6)
            tube(accent, edge+b*1.62*side+A([0, .14, 0]), .07, n=5)
        tube(metal, [pts[0], lug[sx]+A([0, 0, .2])], .14, n=6)
