extends RefCounted
## Apply once to the 72 × 150 × 9 mm phone under BoneAttachment3D.
## The screen faces -Z, 4.8 mm from the device centre.
static func vector(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])

static func apply(phone: Node3D, profile: Dictionary) -> void:
	var a: Array = profile.axes
	phone.transform = Transform3D(Basis(vector(a[0]), vector(a[1]), vector(a[2])), vector(profile.origin))

## For the detachable prop, call before starting a blend and after evaluating
## each pose. Pass the actual grip blend weight (1 between two phone clips).
static func update_visibility(phone: Node3D, grip_weight: float) -> void:
	phone.visible = grip_weight >= 1.0
