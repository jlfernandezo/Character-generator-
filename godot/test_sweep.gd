extends "test_grip.gd"
## Conservative test for a vertical cylinder and linearly moving skin triangles.
## Project the six endpoints into XZ and check the whole swept convex hull.
const RATE := 120
const PARTS := ["hand", "thumb", "index", "middle", "ring", "pinky"]


func gap(points: PackedVector2Array, radius: float) -> float:
	var hull := Geometry2D.convex_hull(points)
	if hull.size() >= 4 and Geometry2D.is_point_in_polygon(Vector2.ZERO, hull):
		return -radius
	var distance := points[0].length_squared()
	for j in range(1, hull.size()):
		var closest := Geometry2D.get_closest_point_to_segment(Vector2.ZERO, hull[j-1], hull[j])
		distance = minf(distance, closest.length_squared())
	return sqrt(distance) - radius


func run():
	for path in OS.get_cmdline_user_args():
		var car := Node3D.new()
		root.add_child(car)
		var model := load_model(path)
		car.add_child(model)
		var sk: Skeleton3D = model.find_children("*", "Skeleton3D", true, false)[0]
		var ap: AnimationPlayer = model.get_node("AnimationPlayer")
		var mesh: MeshInstance3D = model.find_children("piel", "MeshInstance3D", true, false)[0]
		var arr := mesh.mesh.surface_get_arrays(0)
		var ids := PackedInt32Array()
		for i in mesh.skin.get_bind_count():
			var bone := mesh.skin.get_bind_bone(i)
			if bone < 0:
				bone = sk.find_bone(mesh.skin.get_bind_name(i))
			ids.append(bone)
		for phone in [false, true]:
			var side := 1 if phone else 0
			var radius := 0.017 if phone else 0.019
			var pole := Vector2(0.283, -0.38) if phone else Vector2(-0.283, -0.48)
			var adapter := SMS.new(car, PackedVector2Array([pole]), 0)
			adapter.refine_vertical(0, pole, radius, 1.04, 1.60)
			var grip := adapter.attach(sk)
			grip.occupied = Grip.LEFT if phone else Grip.RIGHT
			ap.play("celular-loop" if phone else "reposo-loop")
			var labels := PackedInt32Array()
			for i in arr[Mesh.ARRAY_VERTEX].size():
				var dominant := 4 * int(i)
				for k in range(dominant+1, dominant+4):
					if arr[Mesh.ARRAY_WEIGHTS][k] > arr[Mesh.ARRAY_WEIGHTS][dominant]:
						dominant = k
				var name := String(sk.get_bone_name(ids[arr[Mesh.ARRAY_BONES][dominant]]))
				labels.append(PARTS.find(name.get_slice("_", 0)) if name.ends_with("_"+Grip.SIDES[side]) else -1)
			var triangles := []
			var used := {}
			var indices: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
			for k in range(0, indices.size(), 3):
				var face := indices.slice(k, k+3)
				var parts := [labels[face[0]], labels[face[1]], labels[face[2]]]
				if parts.max() < 0:
					continue
				for v in face:
					used[v] = true
				var region: int = parts[0] if parts.count(parts[0]) >= 2 else -1
				if parts[1] == parts[2]:
					region = parts[1]
				triangles.append([face, region])
			var previous := {}
			var worst := INF
			var contact := [INF, INF, INF, INF, INF, INF]
			var held := 0
			for tick in 3*RATE:
				sk.reset_bone_poses()
				ap.seek(tick/float(RATE), true)
				grip.standing = tick >= 36 and tick < 275
				grip.acceleration = Vector3.FORWARD * (1.4 if tick < 162 else -1.6)
				grip.update_pose(sk, 1.0/RATE)
				var locked: bool = grip.grips.has(side) and grip.grips[side].phase == 1
				if locked:
					held += 1
				var binds: Array[Transform3D] = []
				for j in ids.size():
					binds.append(sk.get_bone_global_pose(ids[j]) * mesh.skin.get_bind_pose(j))
				var current := {}
				for v in used:
					var pos := Vector3.ZERO
					for k in range(v*4, v*4+4):
						var bind := binds[arr[Mesh.ARRAY_BONES][k]]
						pos += (bind * arr[Mesh.ARRAY_VERTEX][v]) * arr[Mesh.ARRAY_WEIGHTS][k]
					current[v] = Vector2(pos.x, pos.z) - pole
				for item in triangles:
					var pts := PackedVector2Array()
					for v in item[0]:
						pts.append(current[v])
					if locked and item[1] >= 0:
						contact[item[1]] = minf(contact[item[1]], gap(pts, radius)*1000)
					for v in item[0]:
						pts.append(previous.get(v, current[v]))
					worst = minf(worst, gap(pts, radius))
				previous = current
			print(path.get_file(), " radius=", radius, " held=", held, " swept min mm=", worst*1000, " palm/digits mm=", contact)
			check(worst >= -0.0001 and held >= 175 and contact.max() <= 7.0, "sweep")
			grip.free()
		car.free()
	quit(1 if errors else 0)
