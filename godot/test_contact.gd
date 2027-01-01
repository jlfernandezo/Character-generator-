extends "test_grip.gd"
## CPU skinning for validation only. No readback in the modifier.
func run():
	for path in OS.get_cmdline_user_args():
		var car := Node3D.new()
		root.add_child(car)
		var model := load_model(path)
		car.add_child(model)
		var sk: Skeleton3D = model.find_children("*", "Skeleton3D", true, false)[0]
		var ap: AnimationPlayer = model.get_node_or_null("AnimationPlayer")
		if ap:
			ap.play("reposo-loop")
		var pole := Vector2(0.28, -0.38)
		var adapter := SMS.new(car, PackedVector2Array([pole]), 0)
		var grip := adapter.attach(sk)
		grip.occupied = Grip.LEFT
		var mesh: MeshInstance3D = model.find_children("piel", "MeshInstance3D", true, false)[0]
		var skin := mesh.skin
		var arrays := mesh.mesh.surface_get_arrays(0)
		var joints := PackedInt32Array()
		for i in skin.get_bind_count():
			var bone := skin.get_bind_bone(i)
			if bone < 0:
				bone = sk.find_bone(skin.get_bind_name(i))
			joints.append(bone)
		var worst := INF
		var nearest := INF
		var farthest := -INF
		for frame in 72:
			sk.reset_bone_poses()
			if ap:
				ap.seek(frame / 24.0, true)
			grip.standing = frame >= 10 and frame < 57
			grip.acceleration = Vector3.FORWARD * (1.12 if frame < 37 else -1.15)
			grip.update_pose(sk, 1.0/24)
			var binds: Array[Transform3D] = []
			for i in joints.size():
				binds.append(sk.get_bone_global_pose(joints[i]) * skin.get_bind_pose(i))
			var gap := INF
			for i in arrays[Mesh.ARRAY_VERTEX].size():
				var v := Vector3.ZERO
				for j in 4:
					var k: int = i*4 + j
					var bind := binds[arrays[Mesh.ARRAY_BONES][k]]
					v += (bind * arrays[Mesh.ARRAY_VERTEX][i]) * arrays[Mesh.ARRAY_WEIGHTS][k]
				gap = minf(gap, Vector2(v.x, v.z).distance_to(pole) - 0.02)
			worst = minf(worst, gap)
			if grip.grips.has(1) and grip.grips[1].phase >= 1:
				nearest = minf(nearest, gap)
				farthest = maxf(farthest, gap)
		print(path.get_file(), " skin mm hold=", nearest*1000, "..", farthest*1000, " cycle min=", worst*1000)
		check(worst > -0.005 and is_finite(nearest) and nearest > -0.005 and farthest < 0.005, "skin gap")
		car.free()
	quit(1 if errors else 0)
