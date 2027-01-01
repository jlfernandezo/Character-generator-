extends SceneTree
# Run with --rendering-method gl_compatibility -s /path/to/npc_faces.gd -- /path/*-npc.glb
func _initialize():
    call_deferred("review")

func review():
    root.size = Vector2i(480, 540)
    root.msaa_3d = Viewport.MSAA_4X
    var cam = Camera3D.new()
    root.add_child(cam)
    var env = Environment.new()
    cam.environment = env
    env.background_mode = Environment.BG_COLOR
    env.background_color = Color("58616a")
    env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
    env.ambient_light_color = Color("e6eef8")
    env.ambient_light_energy = 0.46
    var files = OS.get_cmdline_user_args()
    var cabin = files.has("--cabin")
    var lights = [[-32, -145, 1.05], [-20, 35, 0.58]]
    if cabin:
        files.erase("--cabin")
        # Test a warm overhead fixture and diffuse daylight from one side.
        env.ambient_light_color = Color("eee6da")
        env.ambient_light_energy = 0.39
        lights = [[-71, -164, 0.96], [-13, 102, 0.68]]
    for spec in lights:
        var lamp = DirectionalLight3D.new()
        root.add_child(lamp)
        lamp.rotation_degrees = Vector3(spec[0], spec[1], 0)
        lamp.light_energy = spec[2]
        if cabin:
            lamp.light_color = Color("ffe6cc") if spec[0] == -71 else Color("d2e4ff")
    var animate = files.has("--motion")
    if animate:
        files.remove_at(files.find("--motion"))
    for file in files:
        var loader = GLTFDocument.new()
        var state = GLTFState.new()
        if loader.append_from_file(file, state) != OK:
            quit(1)
            return
        var model = loader.generate_scene(state)
        root.add_child(model)
        var rig = model.find_child("*Esqueleto*", true, false)
        if not rig is Skeleton3D:
            rig = model.find_children("*","Skeleton3D",true,false)[0]
        if rig.get_bone_count() != 53:
            quit(2)
            return
        var meshes = model.find_children("*","MeshInstance3D",true,false)
        var height = 0.0
        var surfaces = 0
        var triangles = 0
        var motions = {}
        for m in meshes:
            for i in m.mesh.get_surface_count():
                surfaces += 1
                var arrays = m.mesh.surface_get_arrays(i)
                triangles += arrays[Mesh.ARRAY_INDEX].size()/3
                for p in arrays[Mesh.ARRAY_VERTEX]:
                    height = max(height, (m.global_transform * p).y)
            for i in m.get_blend_shape_count():
                motions[m.mesh.get_blend_shape_name(i)] = true
        print(file, " ", height, "m ", triangles, " tris ", surfaces, " surfaces ", motions.keys())
        var views = {"front":0, "oblique":42, "profile":90, "room":12}
        if motions.has("blink"):
            views.merge({"lookLeft":0, "half":0, "blink":0, "lookRight":0})
        if animate and motions.has("blink"):
            for frame in 40:
                views["frame%02d" % frame] = 0
        for label in views:
            var room = label == "room"
            var angle = deg_to_rad(views[label])
            var target = Vector3(0, height * (0.52 if room else 0.912), 0)
            cam.fov = 38 if room else 19
            cam.position = target + Vector3(sin(angle),0,-cos(angle)) * (3.4 if room else 1.1)
            cam.look_at(target)
            var weights = {}
            if label.begins_with("frame"):
                var f = float(label.trim_prefix("frame"))
                weights.blink = smoothstep(12., 15., f)*(1.-smoothstep(16., 20., f))
                weights.lookLeft = smoothstep(1., 5., f)*(1.-smoothstep(8., 12., f))
                weights.lookRight = smoothstep(21., 25., f)*(1.-smoothstep(30., 37., f))
            elif label == "half":
                weights.blink = 0.5
            else:
                weights[label] = 1.
            for m in meshes:
                for i in m.get_blend_shape_count():
                    var shape = m.mesh.get_blend_shape_name(i)
                    m.set_blend_shape_value(i, weights.get(shape, 0.))
            await process_frame
            await RenderingServer.frame_post_draw
            if root.get_texture().get_image().save_png(file.get_basename()+("-cabin-" if cabin else "-")+label+".png") != OK:
                quit(3)
                return
        model.free()
    quit()
