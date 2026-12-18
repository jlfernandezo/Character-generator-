"""Blender background utility for rendering calibration frames of a generated GLB."""
import argparse
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('glb',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--yaw',type=float,nargs='+',default=[-35.,35.])
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if not bpy.app.background:
        parser.error('Ejecuta Blender en segundo plano')
    if not all(20 <= abs(a) <= 45 for a in args.yaw):
        parser.error('Giros de 20 a 45 grados')
    if len(args.yaw)>2 or len(args.yaw)==2 and args.yaw[0]*args.yaw[1]>0:
        parser.error('Usa una vista o dos vistas de lados opuestos')
    args.out.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 9
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = 560
    scene.render.resolution_percentage = 100
    scene.world = bpy.data.worlds.new('Estudio')
    scene.world.color = (.096,.124,.16)
    for x,y,z,power,size in [(-1.3,-1.6,2.5,120,1.3),(2,-1,1.7,36,1.6),(1,1,2.5,110,1.2)]:
        bpy.ops.object.light_add(type='AREA',location=(x,y,z))
        light = bpy.context.object
        light.data.energy = power
        light.data.shape = 'DISK'
        light.data.size = size
        light.rotation_euler = (Vector((0,0,1.63))-light.location).to_track_quat('-Z','Y').to_euler()
    bpy.ops.object.camera_add()
    cam = bpy.context.object
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = .327
    bpy.ops.import_scene.gltf(filepath=str(args.glb.resolve()))
    scene.camera = cam
    for obj in scene.objects:
        if obj.animation_data:
            obj.animation_data_clear()
        if obj.type == 'ARMATURE':
            obj.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    eye = next(o for o in scene.objects if o.type=='MESH' and
               ('ojos' in o.name or 'Avellana' in o.name))
    centre = sum((eye.matrix_world@v.co for v in eye.data.vertices),Vector())/len(eye.data.vertices)
    centre += Vector((0,.055,-.022))
    for yaw in [0.,*args.yaw]:
        a = math.radians(-yaw)
        cam.location = centre+Vector((math.sin(a),-math.cos(a),0))
        cam.rotation_euler = (centre-cam.location).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath = str(args.out.resolve()/f'vista-{yaw:g}.png')
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    main()
