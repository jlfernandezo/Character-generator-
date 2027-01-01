extends RefCounted
## One instance per car (PassengerLayout itself can be shared).
const Space = preload("support_space.gd")
const Grip = preload("standing_grip.gd")
var space := Space.new()
var car: Node3D
var floor_y: float


func _init(node: Node3D, barras: PackedVector2Array, piso: float) -> void:
	car = node
	floor_y = piso
	for pos in barras: # already (x, z), not the raw BARRAS table
		space.add(Vector3(pos.x, piso + 1.04, pos.y),
			Vector3(pos.x, piso + 1.60, pos.y), 0.02, 3)


func attach(sk: Skeleton3D) -> Grip:
	var grip := Grip.new()
	sk.add_child(grip)
	if not grip.bind(car, space):
		grip.queue_free()
		return null
	return grip


func sync(grip: Grip, p: Dictionary, slot: Dictionary, accel_local: Vector3,
		busy := Grip.FREE, settled := true) -> void:
	var feet: Vector3 = car.to_local(p.node.global_position)
	var id := grip.get_instance_id()
	grip.occupied = busy | (Grip.LEFT if p.get("cel", false) else Grip.FREE)
	grip.acceleration = accel_local
	var aboard: bool = p.state == "aboard" and not slot.sit and settled \
			and p.get("cpath", []).is_empty() and not p.has("sit_t") and not p.has("stand_t")
	if aboard:
		space.bodies[id] = [feet + Vector3.UP * 0.22, feet + Vector3.UP * 1.56, 0.22]
	else:
		space.bodies.erase(id)
	grip.standing = aboard and space.can_stand(id, feet, 1.78, floor_y)


## Optional one-time refinement of rounded layout coordinates using measured
## rail centre lines in the same frame. Do this before attaching passengers.
func refine_vertical(index: int, center: Vector2, radius: float, low: float, high: float) -> bool:
	if index < 0 or index >= space.rails.size() or not space.claims.is_empty():
		return false
	var rail := space.rails[index]
	if low >= high or radius <= 0 or radius > 0.045 or not center.is_finite():
		return false
	if not is_finite(low) or not is_finite(high) or not is_finite(radius):
		return false
	rail.a = Vector3(center.x, low, center.y)
	rail.b = Vector3(center.x, high, center.y)
	rail.radius = radius
	return true
