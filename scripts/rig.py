"""Anatomical FK rig. All weights evaluated in the common source coordinate system."""
from skeleton import skeleton, hand_frames  # bpy-free, shared with joints.py and the tests
import bpy, numpy as np
from mathutils import Vector,Quaternion
A=np.array
deg=np.deg2rad

def rig_scene(root,bones,scale):
    data=bpy.data.armatures.new('Humanoid')
    obj=bpy.data.objects.new('Rig',data);root.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
    for name,(h,t,parent) in bones.items():
        b=data.edit_bones.new(name)
        b.head=h*scale;b.tail=t*scale
        if parent:b.parent=data.edit_bones[parent]
        if parent and (b.parent.tail-b.head).length<.00001:b.use_connect=True
        if name in ('Jaw','LeftEye','RightEye'):
            # Local X follows the world X, so poses are symmetric and readable.
            direction=(b.tail-b.head).normalized()
            b.align_roll(Vector((1,0,0)).cross(direction))
    bpy.ops.object.mode_set(mode='OBJECT')
    obj.show_in_front=True;data.display_type='STICK';obj.select_set(False)
    return obj

def ramp(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)

def shoulders(points,bones,w):
    """Let the upper torso of a garment follow the clavicle and the arm near each shoulder.

    Only the sleeves used to follow the arm: raising it pinched the seam against a torso
    that stayed with the spine. The blend starts 8.5 cm inside the shoulder joint and
    17 cm below it; past the joint the upper arm leads."""
    x,y,z=points.T
    for side,s in (('Left',1),('Right',-1)):
        sh=bones[side+'UpperArm'][0]
        share=(x*s>0)*ramp((x*s-(abs(sh[0])-8.5))/8.5)*ramp((z-(sh[2]-17))/11)
        lead=ramp((x*s-(abs(sh[0])-2.5))/5)*.5
        for k in w:w[k]=w[k]*(1-share)
        w[side+'Shoulder']=w.get(side+'Shoulder',0)+share*(1-lead)
        w[side+'UpperArm']=w.get(side+'UpperArm',0)+share*lead
    return w

def hinge(points,bones,bone,inner,narrow,wide,shift):
    """Blend into a hinge bone: narrow on the inner side of the fold, wide and shifted toward
    the child on the outer side. The inner skin folds instead of collapsing into itself and
    the elbow point or the kneecap keeps its volume."""
    h,t,_=bones[bone];axis=(t-h)/np.linalg.norm(t-h)
    rel=points-h;along=rel@axis
    radial=rel-along[:,None]*axis
    side=np.asarray(inner,float);side=side-(side@axis)*axis;side/=np.linalg.norm(side)
    f=.5+.5*(radial@side)/np.maximum(np.linalg.norm(radial,axis=1),1e-6)
    width=wide-(wide-narrow)*f
    return ramp((along+width/2-shift*(1-f))/width)

def weights(section,points,bones):
    x,y,z=points.T
    prefix=section[:2];side='Left' if section.endswith(' L') else 'Right'
    one=np.ones(len(z));w={}
    if section.startswith('ACC/'):
        if section.startswith('ACC/camera/UpperChest/neck'):
            # la correa sigue a la cámara cerca de los ojales y al pecho desde ~22 cm
            near=np.linalg.norm(points-bones['Camera'][0],axis=1)
            blend=ramp((22-near)/14)
            return {'UpperChest':1-blend,'Camera':blend}
        if section.startswith('ACC/purse/Chest/'):
            blend=ramp((z-99)/32)
            return {'Hips':1-blend,'Chest':blend}
        return {section.split('/')[2]:one}
    if prefix in ['01','02','03','04']:
        # The nape of the skull (with its hair) lies on the neck tube, below the Head joint. Both take the same
        # blend into Head behind the neck, slower than in front: rigid on Head, the skull's lower edge lifted off
        # the neck when the head bent forward and opened a step at the nape. In front the jaw and the chin stay on
        # the head and the throat, hidden under them, keeps its short blend.
        back=ramp((4-y)/4)
        nape=ramp((z-152)/12)
        if prefix=='04':
            a=ramp((z-145)/6);head=ramp((z-152)/7)*(1-back)+nape*back
            return {'UpperChest':1-a,'Neck':a-head,'Head':head}
        head=1-back+nape*back
        return {'Neck':1-head,'Head':head}
    if prefix=='12':
        return {'Head':one}
    if section in ('07 Falda','06 Abrigo'):
        # A continuous panel follows each leg near its side. The centre blends
        # across the legs. Knee, hip and spine transitions never overlap.
        # A broader blend toward the hem avoids a sudden step at the centre.
        span=8+9*ramp((85-z)/32)
        left=ramp(.5+.5*x/span)
        legs=ramp((96-z)/16)
        knee=ramp((56-z)/12)
        a=ramp((z-97)/16)
        b=ramp((z-111)/14)
        c=ramp((z-125)/14)
        w={'Hips':1-legs-a,'Spine':a-b,'Chest':b-c,'UpperChest':c,
           'LeftUpperLeg':left*(legs-knee),'RightUpperLeg':(1-left)*(legs-knee),
           'LeftLowerLeg':left*knee,'RightLowerLeg':(1-left)*knee}
        return shoulders(points,bones,w) if section=='06 Abrigo' else w
    if prefix in ['05','06']:
        a=ramp((z-97)/16);b=ramp((z-111)/14);c=ramp((z-125)/14)
        return shoulders(points,bones,{'Hips':1-a,'Spine':a-b,'Chest':b-c,'UpperChest':c})
    if section=='07 Continuo':
        # The same vertex can be influenced by both thighs along the inseam.
        left=ramp(.5+x/9)
        result={}
        for suffix,amount in [(' L',left),(' R',1-left)]:
            for joint,value in weights('07 Pierna'+suffix,points,bones).items():
                result[joint]=result.get(joint,0)+value*amount
        return result
    if prefix=='07':
        if 'Pierna' not in section:return {'Hips':one}
        a=ramp((95-z)/15)
        # The knee folds toward the back of the leg.
        b=np.minimum(a,hinge(points,bones,side+'LowerLeg',[0,-1,0],6,13,1.5))
        # The bottom of the leg keeps a share of the foot, more at the back: when the foot points
        # (up to 60 degrees in the capture clips) the hem tilts with the shoe and covers the heel.
        ankle=bones[side+'Foot'][0]
        back=ramp((ankle[1]-y)/4)
        hem=np.minimum(b,(.4+.4*back)*ramp((ankle[2]+8-z)/8))
        return {'Hips':1-a,side+'UpperLeg':a-b,side+'LowerLeg':b-hem,side+'Foot':hem}
    if section=='08 Calcetines':
        # Foot below the ankle, lower leg above: the sock bends with the ankle.
        for name,mask in [('Left',x>0),('Right',x<=0)]:
            foot=ramp((bones[name+'Foot'][0][2]+3-z)/6)
            w[name+'Foot']=mask*foot;w[name+'LowerLeg']=mask*(1-foot)
        return w
    if prefix=='08':
        # The collar of the shoe is soft: its top follows the leg in part.
        for name,mask in [('Left',x>0),('Right',x<=0)]:
            collar=.45*ramp((z-7)/5.5)
            toe=ramp((y-bones[name+'Toes'][0][1]+2)/4)
            w[name+'Toes']=mask*toe*(1-collar);w[name+'Foot']=mask*(1-toe)*(1-collar)
            w[name+'LowerLeg']=mask*collar
        return w
    upper,lower,hand=[side+j for j in ('UpperArm','LowerArm','Hand')]
    if prefix=='11' or 'Puño' in section:return {lower:one}
    def along(name):
        h,t,_=bones[name];d=t-h
        return (points-h)@(d/np.linalg.norm(d))
    if prefix=='09':
        # The elbow folds toward the front of the arm.
        a=ramp((along(upper)+4)/11);b=hinge(points,bones,lower,[0,1,0],4,11,1.2)
        return {side+'Shoulder':1-a,upper:a*(1-b),lower:a*b}
    if prefix!='10':raise ValueError(section)
    a=hinge(points,bones,lower,[0,1,0],4,11,1.2);b=ramp((along(hand)+2.8)/5.6)
    a=np.maximum(a,b)
    w={upper:1-a,lower:a-b,hand:b.copy()}
    # Each vertex follows the phalanx chains it is closest to. Skin in the webs
    # between two fingers shares both chains, so it stretches as one smooth fold
    # instead of tearing into separate flaps when the fingers spread.
    ids=np.flatnonzero(along(hand)>1.0)
    pts=points[ids]
    chains=[];distance=np.full((len(ids),5),np.inf)
    for j,f in enumerate(['Index','Middle','Ring','Little','Thumb']):
        chain=[n for n in bones if n.startswith(side+f)]
        chains.append(chain)
        for n in chain:
            h,t,_=bones[n];d=t-h
            rel=pts-h
            err=rel-np.clip((rel@d)/(d@d),0,1)[:,None]*d
            distance[:,j]=np.minimum(distance[:,j],np.sqrt(np.einsum('ij,ij->i',err,err)))
    share=np.exp(-((distance-distance.min(1,keepdims=True))/.35)**2)
    share[distance-distance.min(1,keepdims=True)>1.05]=0
    share/=share.sum(1,keepdims=True)
    # Dorsal normal of the palm. Over the knuckles the skin stretches across a
    # longer span than in the palmar crease, so it never tears at the bend.
    wr=bones[hand][0]
    dorsal=np.cross(bones[side+'IndexProximal'][0]-wr,bones[side+'LittleProximal'][0]-wr)
    dorsal/=np.linalg.norm(dorsal)
    if (bones[side+'ThumbDistal'][1]-wr)@dorsal>0:dorsal=-dorsal
    for j,chain in enumerate(chains):
        part=share[:,j];keep=part>0
        ii=ids[keep];part=part[keep];prev=np.ones(len(ii))
        for m,n in enumerate(chain):
            h,t,_=bones[n];d=t-h
            # Narrow blends keep each phalanx rigid and fold the skin at the joint.
            along_bone=(points[ii]-h)@(d/np.linalg.norm(d))
            if m==0:
                top=ramp(((points[ii]-h)@dorsal+.2)/.8)
                transition=ramp((along_bone+.5+.6*top)/(1.2+2.4*top))
            else:
                transition=ramp((along_bone+.32)/.64)
            active=np.minimum(prev,transition)
            if m==0:active*=b[ii]
            w[hand if not m else chain[m-1]][ii]-=active*part
            if n not in w:w[n]=np.zeros(len(x))
            w[n][ii]+=active*part;prev=active
    return w

def bind(obj,section,armature,bones,scale,groups=None):
    mesh=obj.data;v=np.empty(3*len(mesh.vertices),np.float32)
    mesh.vertices.foreach_get('co',v)
    if groups is None:groups=weights(section,v.reshape(-1,3)/scale,bones)
    total=np.zeros(len(mesh.vertices),int)
    for name,values in groups.items():
        q=np.rint(np.clip(values,0,1)*1000).astype(int)
        if not q.any():continue
        total+=q
        vg=obj.vertex_groups.new(name=name)
        indices=np.flatnonzero(q);order=indices[np.argsort(q[indices])]
        for batch in np.split(order,np.flatnonzero(np.diff(q[order]))+1):
            vg.add(batch.tolist(),float(q[batch[0]])/1000,'REPLACE')
    if np.max(abs(total-1000))>2:raise ValueError('Pesos incoherentes '+obj.name)
    bpy.context.view_layer.objects.active=obj;obj.select_set(True)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    obj.select_set(False)
    obj.parent=armature
    mod=obj.modifiers.new('Skin','ARMATURE');mod.object=armature

def movement(arm,include,phone=False):
    # Rest, unilateral elbow/knee flexion with head and fingers, rest.
    sc=bpy.context.scene;sc.frame_start=1;sc.frame_end=49;sc.render.fps=24
    changes={'LeftLowerArm':((1,0,0),57),'LeftHand':((0,1,0),-11),'LeftUpperArm':((0,1,0),-13),
             'Head':((0,0,1),-22),'Chest':((0,0,1),5),'RightUpperLeg':((1,0,0),24),
             'RightLowerLeg':((1,0,0),-39),'RightFoot':((1,0,0),9)}
    # Exercise the free hand. Keep the phone grip closed throughout the clip.
    free='Right' if phone else 'Left'
    for n in arm.pose.bones.keys():
        if n.startswith(tuple(free+f for f in ('Index','Middle','Ring','Little'))):
            changes[n]=((0,1,0),-18 if phone else 18)
    for frame,amount in [(1,0),(25,1),(49,0)]:
        for name,(axis,angle) in changes.items():
            p=arm.pose.bones[name];p.rotation_mode='QUATERNION'
            q=p.bone.matrix_local.to_quaternion()
            p.rotation_quaternion=q.inverted()@Quaternion(axis,deg(angle*amount))@q
            if include:p.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=name)
    if include:arm.animation_data.action.name='Prueba_movimiento'
    sc.frame_set(1)


def seat_phone(parts, scale, recipe):
    """Bring the lower edge up to the curled fingers after mesh reduction."""
    from mathutils.bvhtree import BVHTree
    from grip import device_frame
    phones = [o for o,s,_ in parts if s.startswith('ACC/phone/')]
    if not phones:
        return
    skin = next(o for o,s,k in parts if s=='10 Antebrazos '+recipe.get('phone_hand','left')[0].upper() and k=='Piel')
    def surface(obj):
        mesh = obj.data
        xyz = np.empty(3*len(mesh.vertices), dtype=np.float32)
        mesh.vertices.foreach_get('co', xyz)
        return xyz.reshape(-1,3)/scale, [p.vertices[:] for p in mesh.polygons]
    points,faces=surface(skin)
    if len(phones)==1 and len(phones[0].data.vertices)==24:
        # The atlas prop is a closed box. Include triangles with every
        # vertex outside, and skin completely enclosed by the volume.
        from phone_contact import seat
        origin,axes=device_frame(recipe)
        case=(surface(phones[0])[0]-origin)@axes
        skin.data.calc_loop_triangles()
        triangles=np.array([t.vertices[:] for t in skin.data.loop_triangles])
        delta=seat(((points-origin)@axes)[triangles],np.abs(case).max(axis=0))
        offset=Vector((axes@delta)*scale)
        for vertex in phones[0].data.vertices:
            vertex.co+=offset
        phones[0].data.update()
        return
    hand = BVHTree.FromPolygons(points,faces)
    cases = [surface(o) for o in phones]
    _,axes=device_frame(recipe)
    direction=axes[:,0]
    def touches(step):
        return any(hand.overlap(BVHTree.FromPolygons(v+step*direction,f))
                   for v,f in cases)
    # Bracket the first contact in 0.5 mm steps. Keep a small clearance
    # for the animated wrist and quantization of skin weights.
    lo=0.
    while touches(lo) and lo>-.6:
        lo-=.05
    if touches(lo):
        raise ValueError('Revisar el espacio en el agarre del teléfono')
    hi=lo+.05
    while not touches(hi):
        lo,hi=hi,hi+.05
        if hi>1.5:
            raise ValueError('El teléfono queda fuera del alcance de los dedos')
    for _ in range(6):
        mid=(lo+hi)*.5
        if touches(mid):
            hi=mid
        else:
            lo=mid
    shift=Vector((lo-.03)*direction*scale)
    for obj in phones:
        for vertex in obj.data.vertices:
            vertex.co+=shift
        obj.data.update()


def pose_hands(arm, angles, frames):
    """Set the hand bones from resolved angles. angles: {'left': {...} or None, 'right': ...}."""
    import hand as H
    for side in ('Left', 'Right'):
        values = angles.get(side.lower())
        names = [side+'Hand']+[side+b for d in H.BONES.values() for b in d]
        for name in names:
            p = arm.pose.bones[name]
            p.rotation_mode = 'QUATERNION'
            p.rotation_quaternion = (1, 0, 0, 0)
        if values is None:
            continue
        for name, steps in H.rotations(values, side, frames).items():
            p = arm.pose.bones[name]
            q = p.bone.matrix_local.to_quaternion()
            r = Quaternion()
            for axis, angle in steps:
                r = r@Quaternion(Vector(axis), angle)
            p.rotation_quaternion = q.inverted()@r@q


def bake_clips(arm, clips, frames):
    """One action per clip, named pose_<name>, kept on NLA tracks for the glTF exporter."""
    import hand as H
    names = [s+'Hand' for s in ('Left', 'Right')]+[s+b for s in ('Left', 'Right') for d in H.BONES.values() for b in d]
    arm.animation_data_create()
    previous = arm.animation_data.action
    for clip, data in clips.items():
        action = bpy.data.actions.new('pose_'+clip)
        arm.animation_data.action = action
        for key in data['keys']:
            pose_hands(arm, key, frames)
            for name in names:
                arm.pose.bones[name].keyframe_insert(data_path='rotation_quaternion', frame=key['frame'], group=name)
        track = arm.animation_data.nla_tracks.new()
        track.name = action.name
        track.strips.new(action.name, data['keys'][0]['frame'], action)
        track.mute = True
    arm.animation_data.action = previous
    pose_hands(arm, {}, frames)


def hand_contacts(arm, skin, side='Left'):
    """Deepest overlap, in mm, between digits and between fingertips and the palm.

    Each phalanx is a capsule around its bone with the median radius of its own
    skin. A skin vertex of another digit (or of the palm) inside a capsule counts
    by its depth. The proximal half of each first phalanx is left out, since the
    webs join neighbouring fingers there. Compare against the rest pose.
    """
    import hand as H
    graph = bpy.context.evaluated_depsgraph_get()
    ev = skin.evaluated_get(graph)
    mesh = ev.to_mesh()
    n = len(mesh.vertices)
    co = np.empty(3*n, np.float32); mesh.vertices.foreach_get('co', co); co = co.reshape(-1, 3).astype(float)
    ev.to_mesh_clear()
    names = {g.index: g.name for g in skin.vertex_groups}
    owner = ['']*n; best = np.zeros(n)
    for v in skin.data.vertices:
        for g in v.groups:
            if g.weight > best[v.index]:
                best[v.index] = g.weight; owner[v.index] = names[g.group]
    owner = np.array(owner, object)
    world = skin.matrix_world.inverted()@arm.matrix_world
    def segment(name):
        p = arm.pose.bones[name]
        return np.array(world@p.head), np.array(world@p.tail)
    def distance(points, a, b, start=0.):
        d = b-a
        t = np.clip(((points-a)@d)/(d@d), start, 1)
        return np.linalg.norm(points-(a+t[:, None]*d), axis=1), ((points-a)@d)/(d@d)
    capsules = {}
    for digit, bones in H.BONES.items():
        for j, bone in enumerate(bones):
            a, b = segment(side+bone)
            own = co[owner == side+bone]
            r = float(np.median(distance(own, a, b)[0])) if len(own) else 0.
            capsules[(digit, j)] = (a, b, r)
    def vertices(digit, distal_only=False):
        if digit == 'palm':
            return co[owner == side+'Hand']
        bones = H.BONES[digit]
        keep = np.isin(owner, [side+b for b in bones[1:]])
        a, b, _ = capsules[(digit, 0)]
        first = owner == side+bones[0]
        keep |= first & (distance(co, a, b)[1] > .5) if not distal_only else False
        return co[keep]
    def depth(digit, others, distal_only=False):
        deepest = 0.
        for j in range(3):
            if distal_only and j == 0:
                continue
            a, b, r = capsules[(digit, j)]
            dist, t = distance(others, a, b, .5 if j == 0 else 0.)
            if len(dist):
                deepest = max(deepest, r-float(dist.min()))
        return deepest
    pairs = list(zip(H.DIGITS[1:], H.DIGITS[2:]))+[('thumb', d) for d in H.FINGERS]
    out = {}
    for a, b in pairs:
        out[f'{a}-{b}'] = round(max(depth(a, vertices(b)), depth(b, vertices(a)), 0.)*1000, 2)
    palm = vertices('palm')
    for d in H.DIGITS:
        out[f'{d}-palm'] = round(max(depth(d, palm, True), 0.)*1000, 2)
    return out
