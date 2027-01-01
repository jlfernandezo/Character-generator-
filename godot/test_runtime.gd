extends "test_grip.gd"
## Exercise the engine callback (pose changes are temporary during skeleton_updated).
var samples := 0
var error := 0.0


func run():
	var car := Node3D.new()
	root.add_child(car)
	var model := load_model(OS.get_cmdline_user_args()[0])
	car.add_child(model)
	var sk: Skeleton3D = model.find_children("*","Skeleton3D",true,false)[0]
	var ap: AnimationPlayer = model.get_node_or_null("AnimationPlayer")
	if ap:
		ap.play("reposo-loop")
	var adapter := SMS.new(car, PackedVector2Array([Vector2(0.28, -0.38)]), 0)
	var grip := adapter.attach(sk)
	var p := {"node": model, "state": "aboard", "cel": false}
	sk.skeleton_updated.connect(func():
		for g in grip.grips.values():
			if g.phase == 1.0:
				var id := sk.find_bone("hand_" + Grip.SIDES[g.side])
				var point: Vector3 = grip._local * (sk.get_bone_global_pose(id) * g.solution.offset)
				error = maxf(error, point.distance_to(g.point))
				samples += 1
	)
	for i in 120:
		car.position.z += 0.15
		car.rotation.y += 0.001
		adapter.sync(grip, p, {"sit": i > 85}, Vector3.FORWARD)
		await process_frame
	print("engine samples=", samples, " peak mm=", error * 1000)
	check(samples > 25 and error < 0.002 and adapter.space.claims.is_empty(), "engine callback")
	car.free()
	quit(1 if errors else 0)
