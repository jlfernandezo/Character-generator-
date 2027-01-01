extends RefCounted
## One per moving reference frame. All distances are in metres in that frame.
var rails: Array[Dictionary] = []
var obstacles: Array[AABB] = []
var claims: Dictionary = {}
var bodies: Dictionary = {} # owner -> vertical capsule [base, top, radius]


func add(a: Vector3, b: Vector3, radius := 0.02, capacity := 1,
		axis := Vector3.UP, normal := Vector3.ZERO) -> int:
	# For rings and handles use the grippable chord, or a point with an axis.
	if a != b:
		axis = b - a
	if axis.is_zero_approx() or capacity < 1 or radius <= 0 or radius > 0.045:
		return -1
	rails.append({"a": a, "b": b, "axis": axis.normalized(),
		"normal": normal.normalized(), "radius": radius, "capacity": capacity})
	return rails.size() - 1


func available(index: int, point: Vector3) -> bool:
	var count := 0
	for grip in claims.values():
		if point.distance_squared_to(grip.point) < 0.13 ** 2:
			return false
		if grip.index == index:
			count += 1
	return count < rails[index].capacity


static func overlaps(a: Vector3, b: Vector3, c: Vector3, d: Vector3, radius: float) -> bool:
	var pair := Geometry3D.get_closest_points_between_segments(a, b, c, d)
	return pair[0].distance_squared_to(pair[1]) < radius * radius


func clear_path(owner: int, a: Vector3, b: Vector3, radius: float, skip := -1) -> bool:
	for box in obstacles:
		if box.grow(radius).intersects_segment(a, b) != null:
			return false
	for key in bodies:
		if key != owner:
			var other: Array = bodies[key]
			if overlaps(a, b, other[0], other[1], radius + other[2]):
				return false
	for i in rails.size():
		var rail := rails[i]
		if i != skip and overlaps(a, b, rail.a, rail.b, radius + rail.radius):
			return false
	return true


func can_stand(owner: int, feet: Vector3, height: float, floor_y: float, radius := 0.22) -> bool:
	return absf(feet.y - floor_y) <= 0.015 and clear_path(owner,
		feet + Vector3.UP * radius, feet + Vector3.UP * (height - radius), radius)
