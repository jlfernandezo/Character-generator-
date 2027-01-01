extends "test_grip.gd"
## Supply two animated LODs of one passenger, low then high.
const HZ := 120


func run():
	var paths := OS.get_cmdline_user_args()
	if paths.size() != 2:
		printerr("Expected two animated LODs")
		quit(1)
		return
	var car := Node3D.new()
	root.add_child(car)
	var adapter := SMS.new(car, PackedVector2Array([Vector2(0.28, -0.38), Vector2(-0.52, -1.6)]), 0)
	check(adapter.refine_vertical(0, Vector2(0.283, -0.38), 0.017, 1.04, 1.60), "narrow")
	check(adapter.refine_vertical(1, Vector2(-0.523, -1.6), 0.019, 1.04, 1.60), "wide")
	var people := []
	for i in 2:
		var model := load_model(paths[0])
		car.add_child(model)
		if i:
			model.position = Vector3(-0.24, 0, -1.12)
		var sk: Skeleton3D = model.find_children("*", "Skeleton3D", true, false)[0]
		people.append({"node": model, "state": "aboard", "cel": i == 0, "sk": sk,
			"grip": adapter.attach(sk), "slot": {"sit": false}, "busy": 0 if i == 0 else Grip.RIGHT})
	var held := [0, 0]
	var jumps := [0.0, 0.0]
	for tick in 4 * HZ:
		for i in 2:
			var p: Dictionary = people[i]
			var side := 1-i
			var hand: String = "hand_" + Grip.SIDES[side]
			var changing := tick == HZ + 12
			var before := Vector3.ZERO
			if changing:
				before = p.sk.get_bone_global_pose(p.sk.find_bone(hand)).origin
				var next := load_model(paths[1])
				car.add_child(next)
				next.transform = p.node.transform
				p.sk = next.find_children("*", "Skeleton3D", true, false)[0]
				var replacement := adapter.attach(p.sk)
				check(replacement.inherit_grips(p.grip), "inherit")
				p.node.free()
				p.node = next
				p.grip = replacement
			var clip := "celular-loop" if p.cel else "reposo-loop"
			if tick >= 2*HZ:
				p.state = "alight"
				p.cpath = [Vector3.ZERO]
			if tick >= 5*HZ/2:
				clip = "sentarse" if i else "caminar-loop"
				check(p.grip.grips.is_empty(), "release before locomotion")
			var ap: AnimationPlayer = p.node.get_node("AnimationPlayer")
			p.sk.reset_bone_poses()
			if tick == 0 or changing:
				ap.play(clip)
				ap.seek(tick / float(HZ), true)
			else:
				if tick == 5*HZ/2:
					ap.play(clip, 0.20)
				ap.advance(1.0/HZ)
			var busy: int = p.sk.find_bone("hand_" + Grip.SIDES[i])
			var original: Quaternion = p.sk.get_bone_pose_rotation(busy)
			adapter.sync(p.grip, p, p.slot, Vector3.FORWARD * (1.45 if tick < 1.25 * HZ else -1.6), p.busy)
			p.grip.update_pose(p.sk, 1.0/HZ)
			check(original.is_equal_approx(p.sk.get_bone_pose_rotation(busy)), "busy arm")
			if changing:
				jumps[i] = before.distance_to(p.sk.get_bone_global_pose(p.sk.find_bone(hand)).origin)
				check(jumps[i] < 0.015, "LOD jump")
			if p.grip.grips.has(side) and p.grip.grips[side].phase == 1:
				held[i] += 1
		if tick == HZ + 12:
			check(adapter.space.claims.size() == 2 and adapter.space.bodies.size() == 2, "ownership")
	print("hold samples=", held, " LOD wrist delta m=", jumps)
	check(held.min() > HZ and adapter.space.claims.is_empty(), "both holds")
	car.free()
	quit(1 if errors else 0)
