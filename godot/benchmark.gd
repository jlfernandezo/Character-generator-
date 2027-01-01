extends "test_grip.gd"
## Time only the modifier under contention. Excludes animation and rendering.
func run():
	var model := load_model(OS.get_cmdline_user_args()[0])
	var car := Node3D.new()
	root.add_child(car)
	var source: Skeleton3D = model.find_children("*", "Skeleton3D", true, false)[0]
	var crowd := []
	var space := Space.new()
	for i in 24:
		var sk := source.duplicate() as Skeleton3D
		car.add_child(sk)
		sk.position = Vector3((i % 4)*1.1, 0, floori(i/4.0)*1.2)
		var grip := Grip.new()
		sk.add_child(grip)
		grip.bind(car, space)
		grip.standing = true
		var p := sk.position + Vector3(0.2, 0, -0.54)
		space.add(p + Vector3.UP, p + Vector3.UP * 1.65)
		space.bodies[grip.get_instance_id()] = [sk.position, sk.position + Vector3.UP * 1.6, 0.22]
		crowd.append(grip)
	model.free()
	var times := []
	for frame in 180:
		for grip in crowd:
			grip.get_skeleton().reset_bone_poses()
		var start := Time.get_ticks_usec()
		for grip in crowd:
			grip.update_pose(grip.get_skeleton(), 1.0/60)
		var elapsed := Time.get_ticks_usec() - start
		if frame == 0:
			print("first search us=", elapsed)
		if frame > 30:
			times.append(elapsed)
	times.sort()
	print("24 NPC claims=", space.claims.size(), " median us=", times[74], " p95 us=", times[141])
	check(space.claims.size() == 24, "crowd")
	car.free()
	quit(1 if errors else 0)
