extends SceneTree
## Copy into a scratch project with phone_attachment.gd and import the GLBs first.
const Attachment = preload("res://phone_attachment.gd")

func _initialize():
	call_deferred("run")

func run():
	for path in OS.get_cmdline_user_args():
		var model = load(path).instantiate()
		root.add_child(model)
		var rig: Skeleton3D = model.find_children("*", "Skeleton3D", true, false)[0]
		var player: AnimationPlayer = model.find_children("*", "AnimationPlayer", true, false)[0]
		var hand := rig.find_bone("hand_l")
		var thumb := rig.find_bone("thumb_03_l")
		var profile_path := path.get_basename() + ".phone.json"
		var surfaces := 0
		var triangles := 0
		for mesh in model.find_children("*", "MeshInstance3D", true, false):
			for i in mesh.mesh.get_surface_count():
				surfaces += 1
				triangles += mesh.mesh.surface_get_array_index_len(i) / 3
		var profile = JSON.parse_string(FileAccess.get_file_as_string(profile_path))
		hand = rig.find_bone(profile.bone)
		thumb = rig.find_bone("thumb_03_" + profile.bone.right(1))
		var anchor := BoneAttachment3D.new()
		rig.add_child(anchor)
		anchor.bone_name = profile.bone
		var phone := MeshInstance3D.new()
		anchor.add_child(phone)
		if not profile.embedded:
			phone.mesh = BoxMesh.new()
			phone.mesh.size = Vector3(.072, .15, .009)
		Attachment.apply(phone, profile)
		var data := hand_data(model.find_child("piel", true, false),rig,hand)
		if abs(phone.transform.basis.determinant() - 1) > .001 or data.faces.is_empty():
			quit(2)
			return
		var hits := 0
		var clips := 0
		var frames := 0
		var travel := 0.0
		for name in player.get_animation_list():
			if not ("celular" in name or "telefono" in name):
				continue
			clips += 1
			player.play(name)
			var start := Vector3.ZERO
			for i in range(roundi(player.get_animation(name).length * 48) + 1):
				player.seek(i / 48.0, true)
				rig.force_update_all_bone_transforms()
				var p := rig.get_bone_global_pose(hand).affine_inverse() * rig.get_bone_global_pose(thumb).origin
				if i == 0:
					start = p
				travel = maxf(travel, p.distance_to(start))
				if not check_frame(data,rig,rig.get_bone_global_pose(hand)*phone.transform,Attachment.vector(profile.half)):
					hits += 1
				frames += 1
		hits += transitions(player,data,rig,hand,phone,profile,path)
		print(path, " bones ", rig.get_bone_count(), " triangles ", triangles, " surfaces ", surfaces, " clips ", clips, " frames ", frames, " thumb mm ", travel*1000," hits ",hits)
		if clips != 3 or rig.get_bone_count() != 53 or hits > 0 or (profile.action == "browse" and travel < .003) or triangles > 14000:
			quit(1)
			return
		model.free()
	quit(0)

# Clip each candidate triangle to the six box planes in phone space.
func intersects(a: Vector3, b: Vector3, c: Vector3, half: Vector3) -> bool:
	var lo := a.min(b).min(c)
	var hi := a.max(b).max(c)
	if lo.x > half.x or lo.y > half.y or lo.z > half.z or hi.x < -half.x or hi.y < -half.y or hi.z < -half.z:
		return false
	var poly := PackedVector3Array([a,b,c])
	for axis in 3:
		for signum in [-1.0, 1.0]:
			var result := PackedVector3Array()
			var prev := poly[-1]
			var d: float = prev[axis]*signum - half[axis]
			for v in poly:
				var e: float = v[axis]*signum - half[axis]
				if (d < 0) != (e < 0):
					result.append(prev.lerp(v, d/(d-e)))
				if e < 0:
					result.append(v)
				d = e
				prev = v
			if result.is_empty():
				return false
			poly = result
	return true


func hand_data(skin: MeshInstance3D, rig: Skeleton3D, hand: int) -> Dictionary:
	var arrays := skin.mesh.surface_get_arrays(0)
	var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var bones: PackedInt32Array = arrays[Mesh.ARRAY_BONES]
	var weights: PackedFloat32Array = arrays[Mesh.ARRAY_WEIGHTS]
	var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
	var ids := PackedInt32Array()
	var active := {}
	for i in skin.skin.get_bind_count():
		var bone := rig.find_bone(skin.skin.get_bind_name(i))
		if bone < 0:
			bone = skin.skin.get_bind_bone(i)
		ids.append(bone)
		while bone >= 0 and bone != hand:
			bone = rig.get_bone_parent(bone)
		if bone == hand:
			active[i] = true
	var used := {}
	var faces := PackedInt32Array()
	for i in range(0,indices.size(),3):
		var include := false
		for j in 3:
			for k in 4:
				var index := indices[i+j]*4+k
				if weights[index] > 0 and active.has(bones[index]):
					include = true
		if include:
			for j in 3:
				used[indices[i+j]] = true
				faces.append(indices[i+j])
	return {"vertices":vertices, "bones":bones, "weights":weights, "ids":ids,
		"used":used.keys(), "faces":faces, "skin":skin.skin}


func check_frame(data: Dictionary, rig: Skeleton3D, device: Transform3D, half: Vector3) -> bool:
	var transforms: Array[Transform3D] = []
	for j in data.ids.size():
		transforms.append(device.affine_inverse() * rig.get_bone_global_pose(data.ids[j]) * data.skin.get_bind_pose(j))
	var points := PackedVector3Array()
	points.resize(data.vertices.size())
	for index in data.used:
		var p := Vector3.ZERO
		for k in 4:
			var i: int = 4*index+k
			if data.weights[i] > 0:
				p += (transforms[data.bones[i]] * data.vertices[index]) * data.weights[i]
		points[index] = p
	data.points = points
	var f: PackedInt32Array = data.faces
	for i in range(0,f.size(),3):
		if intersects(points[f[i]], points[f[i+1]], points[f[i+2]], half):
			return false
	return true

# Save actual post-blend skin samples for Blender's nonincident triangle test.
func transitions(player: AnimationPlayer, data: Dictionary, rig: Skeleton3D,
		hand: int, phone: Node3D, profile: Dictionary, path: String) -> int:
	var dump := FileAccess.open(path.get_basename()+".hands", FileAccess.WRITE)
	var lookup := {}
	var rest := PackedVector3Array()
	var faces := PackedInt32Array()
	for i in data.used:
		lookup[i] = rest.size()
		rest.append(data.vertices[i])
	for i in data.faces:
		faces.append(lookup[i])
	dump.store_32(rest.size())
	dump.store_32(faces.size())
	dump.store_buffer(rest.to_byte_array())
	dump.store_buffer(faces.to_byte_array())
	var hits := 0
	var shown := 0
	player.stop()
	for clip in ["celular","sentado-celular","telefono","reposo"]:
		if not player.has_animation(clip):
			return 1
	for mid_swipe in [false, true]:
		player.play("reposo")
		player.advance(0)
		var gripping: bool = profile.embedded
		for clip in ["celular","sentado-celular","telefono","reposo"]:
			var next: bool = profile.embedded or clip != "reposo"
			if not profile.embedded:
				Attachment.update_visibility(phone, float(gripping and next))
			player.play(clip, .25)
			for i in range(1, 17):
				player.advance(1.0/48)
				rig.force_update_all_bone_transforms()
				if not profile.embedded:
					Attachment.update_visibility(phone, 1.0 if gripping and next else (minf(i/12.0,1) if next else 0.0))
				var clear := check_frame(data,rig,rig.get_bone_global_pose(hand)*phone.transform,Attachment.vector(profile.half))
				if phone.visible:
					shown += 1
					if not clear:
						hits += 1
				var pose := PackedVector3Array()
				for index in data.used:
					pose.append(data.points[index])
				dump.store_buffer(pose.to_byte_array())
			gripping = next
			if mid_swipe and "celular" in clip:
				player.seek(player.current_animation_length * .48, true)
	dump.close()
	print("blend samples 128, visible ",shown,", hits ",hits)
	return hits if shown == (128 if profile.embedded else 74) else 1
