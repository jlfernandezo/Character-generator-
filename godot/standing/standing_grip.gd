extends SkeletonModifier3D
## Add as last modifier under a MakeHuman game-engine Skeleton3D.
const Space = preload("support_space.gd")
const SIDES := ["l", "r"]
# Calibrated MCP, PIP and DIP angles, in degrees for MakeHuman rest axes.
const CURL := {
	"index": [33, 38, 51], "middle": [20, 80, 29], "ring": [26, 59, 31],
	"pinky": [40, 38, 48], "thumb": [72, 32, 30]
}
const FREE := 0
const LEFT := 1
const RIGHT := 2

var space: Space
var frame: Node3D
var standing := false
var occupied := FREE
var acceleration := Vector3.ZERO
var grips: Dictionary = {}
var lean := Vector3.ZERO
var _arms := []
var _spine := -1
var _retry := 0.0
var _brace := false
var _local: Transform3D
var _inverse: Transform3D


func bind(car: Node3D, supports: Space) -> bool:
	detach()
	var sk := get_skeleton()
	if not sk or not car or not supports:
		return false
	_spine = sk.find_bone("spine_01")
	for side in SIDES:
		var arm := PackedInt32Array()
		for part in ["upperarm", "lowerarm", "hand", "middle_01"]:
			arm.append(sk.find_bone(part + "_" + side))
		if arm.has(-1) or _spine < 0:
			_arms.clear()
			return false
		_arms.append(arm)
	frame = car
	space = supports
	return true


func detach() -> void:
	if space:
		for grip in grips.values():
			space.claims.erase(grip.key)
		space.bodies.erase(get_instance_id())
	grips.clear()
	_arms.clear()
	space = null
	lean = Vector3.ZERO
	_retry = 0
	_brace = false


func _exit_tree() -> void:
	detach()


func _process_modification() -> void:
	update_pose(get_skeleton(), get_process_delta_time())


func update_pose(sk: Skeleton3D, dt: float) -> void:
	if not space:
		return
	if not is_instance_valid(frame):
		detach()
		return
	_local = frame.global_transform.affine_inverse() * sk.global_transform
	_inverse = _local.affine_inverse()
	var force := acceleration.slide(Vector3.UP).limit_length(3.0)
	_brace = force.length() > (0.8 if _brace else 1.25)
	var aim := force.cross(Vector3.UP) * (0.028 if standing else 0.0)
	lean = lean.lerp(aim, 1.0 - exp(-7.0 * dt))
	if lean.length() > 0.0001:
		var spine := sk.get_bone_global_pose(_spine)
		spine.basis = Basis((_inverse.basis * lean).normalized(), lean.length()) * spine.basis
		sk.set_bone_global_pose(_spine, spine)

	var wanted := 0
	if standing:
		wanted = 2 if _brace else 1
	var keep := 0
	for side in grips.keys():
		var g: Dictionary = grips[side]
		# A newly active prop owns its arm from its first frame.
		if occupied & (1 << side):
			space.claims.erase(g.key)
			grips.erase(side)
			continue
		var solution := _solve(sk, side, g)
		if keep >= wanted or solution.is_empty():
			g.releasing = true
		if not g.releasing:
			keep += 1
		g.phase = clampf(g.phase + dt * (-2.4 if g.releasing else 2.1), 0, 1)
		if g.phase <= 0:
			space.claims.erase(g.key)
			grips.erase(side)
			continue
		if not solution.is_empty():
			g.solution = solution
		_pose(sk, side, g)
	_retry -= dt
	if _retry <= 0 and grips.size() < wanted:
		_retry = 0.18
		_find(sk)


func _find(sk: Skeleton3D) -> void:
	var best := {}
	var cost := INF
	for side in 2:
		if grips.has(side) or occupied & (1 << side):
			continue
		var arm: PackedInt32Array = _arms[side]
		var shoulder := _local * sk.get_bone_global_pose(arm[0]).origin
		var forward := (_local.basis * Vector3.FORWARD).normalized()
		for i in space.rails.size():
			var rail := space.rails[i]
			var near: Vector3 = rail.a
			if rail.a != rail.b:
				near = Geometry3D.get_closest_point_to_segment(shoulder, rail.a, rail.b)
			if near.distance_squared_to(shoulder) > 0.85 ** 2:
				continue
			for shift in [0.0, 0.15, -0.15, 0.30, -0.30]:
				var p: Vector3 = near + rail.axis * shift
				if (p - rail.a).dot(p - rail.b) > 0.00001 or not space.available(i, p):
					continue
				var delta := p - shoulder
				if delta.dot(forward) < 0.045 or delta.dot(rail.normal) > 0:
					continue
				var z: Vector3 = rail.axis
				if z.dot(Vector3.DOWN) < -0.01 or (absf(z.y) < 0.01 and z.dot(forward.cross(Vector3.UP)) < 0):
					z = -z
				var y := delta.slide(z).normalized()
				if y.is_zero_approx():
					continue
				var score := absf(delta.length() - 0.46) + absf(delta.y) * 0.35
				if score >= cost:
					continue
				var g := {"side": side, "point": p, "index": i, "basis": Basis(y.cross(z), y, z),
					"phase": 0.0, "releasing": false, "key": get_instance_id() * 2 + side}
				var solution := _solve(sk, side, g)
				if solution.is_empty():
					continue
				# A straighter wrist leaves room for sway during braking.
				score += 0.32 * (1.0 - solution.alignment)
				if score >= cost:
					continue
				g.solution = solution
				best = g
				cost = score
	if not best.is_empty():
		grips[best.side] = best
		space.claims[best.key] = best


func _solve(sk: Skeleton3D, side: int, g: Dictionary) -> Dictionary:
	var arm: PackedInt32Array = _arms[side]
	var s := sk.get_bone_global_pose(arm[0]).origin
	var a := sk.get_bone_pose_position(arm[1]).length()
	var b := sk.get_bone_pose_position(arm[2]).length()
	var sign_x := -1.0 if side == 0 else 1.0
	var basis: Basis = (_inverse.basis * g.basis).orthonormalized()
	var knuckle := sk.get_bone_rest(arm[3]).origin
	var radius: float = space.rails[g.index].radius / (_local.basis * basis.x).length()
	# Calibrated against skinned vertices from both 8k and 14k exports.
	# Leave room at the thumb web on thicker posts after hand-weight smoothing.
	var clearance := clampf((radius - 0.017) * 0.10, 0.0, 0.002)
	var offset := Vector3(sign_x * (radius + 0.321 * knuckle.y + clearance),
		0.855 * knuckle.y + 0.5 * clearance, knuckle.z)
	var w: Vector3 = _inverse * g.point - basis * offset
	var d := w.distance_to(s)
	if d > (a + b) * 0.988 or d < maxf(absf(a - b), (a + b) * 0.34):
		return {}
	var axis := (w - s) / d
	# Keep a reaching arm on its own side of the sternum.
	if w.x * sign_x < -0.04:
		return {}
	var pole := Vector3(sign_x * 0.65, -1, 0.25).slide(axis).normalized()
	var along := (a*a + d*d - b*b) / (2*d)
	var e := s + axis * along + pole * sqrt(maxf(0, a*a - along*along))
	if (e - s).normalized().dot(Vector3.BACK) > 0.69:
		return {}
	if pole.is_zero_approx() or basis.y.dot((w - e).normalized()) < 0.24:
		return {}
	var id := get_instance_id()
	var elbow := _local * e
	var wrist := _local * w
	if not space.clear_path(id, _local * s, elbow, 0.055) or not space.clear_path(id, elbow, wrist, 0.043):
		return {}
	if not space.clear_path(id, wrist, g.point, 0.06, g.index):
		return {}
	if occupied & (1 << (1 - side)):
		var prop := _local * sk.get_bone_global_pose(_arms[1-side][2]).origin
		if Space.overlaps(elbow, g.point, prop, prop + Vector3.UP * 0.12, 0.16):
			return {}
	return {"elbow": e, "wrist": w, "basis": basis, "offset": offset,
		"radius": radius, "alignment": basis.y.dot((w-e).normalized())}


func _pose(sk: Skeleton3D, side: int, g: Dictionary) -> void:
	var arm: PackedInt32Array = _arms[side]
	var weight := smoothstep(0, 1, g.phase)
	var solution: Dictionary = g.solution
	# Interpolate the wrist in space first. Blending bone rotations alone can
	# swing the fingertips through a pole even when both endpoints are clear.
	var shoulder := sk.get_bone_global_pose(arm[0]).origin
	var elbow := sk.get_bone_global_pose(arm[1]).origin
	var hand := sk.get_bone_global_pose(arm[2])
	var outward: Vector3 = solution.basis.x * (1 if side == 0 else -1)
	var wrist := hand.origin.lerp(solution.wrist, smoothstep(0, 0.64, g.phase))
	wrist += outward * 0.12 * smoothstep(0, 0.45, g.phase) * (1 - smoothstep(0.58, 1, g.phase))
	var axis := (wrist - shoulder).normalized()
	var a := shoulder.distance_to(elbow)
	var b := elbow.distance_to(hand.origin)
	var d := clampf(wrist.distance_to(shoulder), absf(a-b)+0.0001, a+b)
	wrist = shoulder + axis * d
	var along := (a*a + d*d - b*b) / (2*d)
	var pole := (elbow.lerp(solution.elbow, weight) - shoulder).slide(axis).normalized()
	var bend := shoulder + axis * along + pole * sqrt(maxf(0, a*a - along*along))
	for j in 2:
		var current := sk.get_bone_global_pose(arm[j])
		var child := sk.get_bone_global_pose(arm[j+1]).origin
		var target := bend if j == 0 else wrist
		var swing := Quaternion((child - current.origin).normalized(), (target - current.origin).normalized())
		current.basis = Basis(swing) * current.basis
		sk.set_bone_global_pose(arm[j], current)
	hand.origin = sk.get_bone_global_pose(arm[2]).origin
	hand.basis = hand.basis.orthonormalized().slerp(solution.basis, smoothstep(0, 0.60, g.phase))
	sk.set_bone_global_pose(arm[2], hand)
	for digit in ["index", "middle", "ring", "pinky", "thumb"]:
		var angles: Array = CURL[digit]
		var close := smoothstep(0.55, 0.90, g.phase) if digit == "thumb" else smoothstep(0.72, 1, g.phase)
		for j in 3:
			var bone := sk.find_bone("%s_0%d_%s" % [digit, j+1, SIDES[side]])
			if bone >= 0:
				var rest := sk.get_bone_rest(bone).basis.get_rotation_quaternion()
				var angle: float = angles[j]
				# Open the metacarpal joints slightly for thicker tubes.
				if j == 0 and digit in ["middle", "ring"]:
					angle -= clampf((solution.radius - 0.019) * 1800.0, 0.0, 5.0)
				if j == 0 and digit == "thumb":
					angle += clampf((solution.radius - 0.017) * 500.0, 0.0, 1.0) * 3.5
				var curl := Quaternion(Vector3.LEFT, deg_to_rad(angle))
				sk.set_bone_pose_rotation(bone, sk.get_bone_pose_rotation(bone).slerp(
					rest * curl, close))


## Call on a newly bound modifier before removing the old LOD.
## Both skeletons must represent the same passenger in the same frame and clip.
func inherit_grips(previous: SkeletonModifier3D) -> bool:
	if not is_instance_valid(previous) or previous == self or not space or not grips.is_empty():
		return false
	if previous.get_script() != get_script() or previous.space != space or previous.frame != frame:
		return false
	standing = previous.standing
	occupied = previous.occupied
	acceleration = previous.acceleration
	lean = previous.lean
	_brace = previous._brace
	_retry = previous._retry
	var old_id := previous.get_instance_id()
	var id := get_instance_id()
	if space.bodies.has(old_id):
		space.bodies[id] = space.bodies[old_id]
	for side in previous.grips:
		var g: Dictionary = previous.grips[side]
		space.claims.erase(g.key)
		g.key = id * 2 + side
		space.claims[g.key] = g
		grips[side] = g
	previous.grips.clear()
	previous.detach()
	return true
