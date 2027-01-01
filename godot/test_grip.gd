extends SceneTree
const SMS = preload("standing/sms2.gd")
const Grip = SMS.Grip
const Space = SMS.Space
var errors := 0


func _initialize():
	call_deferred("run")


func check(condition: bool, message: String):
	if not condition:
		errors += 1
		if errors <= 10:
			printerr(message)


func load_model(path: String) -> Node3D:
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	if doc.append_from_file(path, state) != OK:
		return null
	return doc.generate_scene(state)


func run():
	var args := OS.get_cmdline_user_args()
	check(not args.is_empty(), "Pass absolute --rig sms2 GLB paths")
	for path in args:
		var model := load_model(path)
		if not model:
			check(false, path)
			continue
		var car := Node3D.new()
		root.add_child(car)
		car.add_child(model)
		car.position = Vector3(20, 4, -35)
		car.rotation.y = 1.25
		var sk: Skeleton3D = model.find_children("*", "Skeleton3D", true, false)[0]
		var bridge := SMS.new(car, PackedVector2Array([Vector2(-0.21,-0.54), Vector2(0.21,-0.54)]), 0)
		var grip := bridge.attach(sk)
		check(grip != null and sk.get_bone_count() == 53, "rig")
		var space := bridge.space
		check(not space.can_stand(0, Vector3.UP, 1.8, 0), "floating")
		check(not space.can_stand(0, Vector3(-0.21,0,-0.54), 1.8, 0), "pole")
		space.obstacles.append(AABB(Vector3(-0.4,0,-0.2), Vector3(0.8,0.6,0.5)))
		check(not space.can_stand(0, Vector3.ZERO, 1.8, 0), "seat")
		space.obstacles.clear()
		var p := {"node": model, "state": "aboard", "cel": false}
		var slot := {"sit": false}
		var player: AnimationPlayer = model.get_node_or_null("AnimationPlayer")
		for clip in (["reposo-loop","esperar-loop","celular-loop"] if player else ["rest"]):
			p.cel = clip == "celular-loop"
			var frames := 100
			if player:
				player.play(clip)
				frames = maxi(frames, ceili(player.current_animation_length * 60))
			var peak := 0.0
			var held := 0
			var max_step := 0.0
			var previous := Vector3.ZERO
			for i in frames + 40:
				sk.reset_bone_poses()
				if player:
					player.advance(1.0/60)
				var foot := sk.get_bone_global_pose(sk.find_bone("foot_l"))
				var hand := sk.get_bone_pose_rotation(sk.find_bone("hand_l"))
				slot.sit = i >= frames
				bridge.sync(grip, p, slot, Vector3.FORWARD * (1.5 if i < frames/2 else -1.5))
				grip.update_pose(sk, 1.0/60)
				check(foot.is_equal_approx(sk.get_bone_global_pose(sk.find_bone("foot_l"))), "foot")
				if p.cel:
					check(hand.is_equal_approx(sk.get_bone_pose_rotation(sk.find_bone("hand_l"))), "phone")
				var pos := sk.get_bone_global_pose(sk.find_bone("hand_r")).origin
				if i > 0:
					max_step = maxf(max_step, previous.distance_to(pos))
				previous = pos
				for g in grip.grips.values():
					if g.phase >= 1:
						var bone := sk.find_bone("hand_" + Grip.SIDES[g.side])
						var point: Vector3 = grip._local * (sk.get_bone_global_pose(bone) * g.solution.offset)
						peak = maxf(peak, point.distance_to(g.point))
						held += 1
			print(path.get_file(), " ", clip, " contacts=", held, " peak_mm=", peak*1000, " step_mm=", max_step*1000)
			check(held > frames * (0.5 if p.cel else 1.1) and peak < 0.002, "contact")
			check(max_step < 0.09, "wrist jump")
			check(space.claims.is_empty() and grip.lean.length() < 0.001, "release")
			slot.sit = false
		grip.detach()
		sk.reset_bone_poses()
		test_space(car, sk, grip)
		car.free()
	quit(1 if errors else 0)


func test_space(car: Node3D, sk: Skeleton3D, grip: Grip):
	var space := Space.new()
	var p := Vector3(0.2,1.44,-0.54)
	space.add(p, p)
	grip.bind(car, space)
	grip.standing = true
	grip.occupied = 3
	grip.update_pose(sk, 0.2)
	check(grip.grips.is_empty(), "both occupied")
	grip.occupied = 1
	space.bodies[42] = [p, p + Vector3.UP, 0.2]
	grip.update_pose(sk, 0.2)
	check(grip.grips.is_empty(), "bystander")
	space.bodies.clear()
	grip.update_pose(sk, 0.2)
	check(grip.grips.has(1) and not space.available(0, p), "point")
	grip.detach()
	check(space.available(0, p), "cleanup")
	space = Space.new()
	grip.bind(car, space)
	grip.standing = true
	grip.occupied = Grip.FREE
	grip.acceleration = Vector3.ZERO
	space.add(Vector3(0, 2.5, -2), Vector3(1, 2.5, -2))
	grip.update_pose(sk, 0.2)
	check(grip.grips.is_empty(), "out of reach")
	space.add(Vector3(-0.6, 1.60, -0.40), Vector3(0.6, 1.60, -0.40), 0.02, 2)
	grip.update_pose(sk, 0.2)
	check(grip.grips.size() == 1, "horizontal")
	grip.occupied = 3
	grip.update_pose(sk, 0.2)
	check(space.claims.is_empty(), "prop takeover")
