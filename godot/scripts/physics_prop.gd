class_name PhysicsProp
extends RigidBody3D
## Rigid body that follows the altitude gravity model and floats by density
## (Archimedes: buoyant force = water density * submerged volume * g).
## With a non-empty item_id it can be picked up.

var item_id := ""
var count := 1
var label_key := ""
var density := 500.0
var half_span := 0.25
var lit := false
var burn_left := 0.0
var _light: FlickerLight


func setup(id: String, amount: int, size: Vector3, mass_kg: float, dens: float, visual: Node3D, label := "") -> void:
	item_id = id
	count = amount
	label_key = label if label != "" else "item_" + id
	density = dens
	mass = mass_kg
	half_span = maxf(size.y, minf(size.x, size.z)) * 0.5
	var col := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = size
	col.shape = shape
	add_child(col)
	add_child(visual)
	continuous_cd = true


func ignite(seconds := 120.0) -> void:
	lit = true
	burn_left = seconds
	item_id = ""
	_light = FlickerLight.new()
	_light.light_color = Color(1.0, 0.25, 0.15)
	_light.base_energy = 3.0
	_light.flicker = 0.35
	_light.omni_range = 14.0
	_light.position = Vector3(0, 0.2, 0)
	add_child(_light)


func pickup_id() -> String:
	return item_id


func pickup_count() -> int:
	return count


func display_name() -> String:
	return ItemDB.text(label_key)


func _physics_process(delta: float) -> void:
	var y := global_position.y
	var g := Game.gravity_at(y)
	gravity_scale = g / Game.G0
	var frac := clampf((Game.SEA_LEVEL - (y - half_span)) / (2.0 * half_span), 0.0, 1.0)
	if frac > 0.0:
		var volume := mass / density
		apply_central_force(Vector3.UP * Game.WATER_DENSITY * volume * frac * g)
		linear_damp = lerpf(0.1, 2.5, frac)
		angular_damp = lerpf(0.2, 2.5, frac)
	else:
		linear_damp = 0.02 * Game.air_density_at(y)
		angular_damp = 0.1
	if lit:
		burn_left -= delta
		if burn_left <= 0.0:
			queue_free()
	if y < Island.SEABED - 60.0:
		queue_free()
