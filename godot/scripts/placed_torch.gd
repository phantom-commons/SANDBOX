class_name PlacedTorch
extends StaticBody3D
## A torch planted in the ground. Lights the area at night; press E to take it back.


func _ready() -> void:
	var visual := ItemDB.build_visual("torch")
	visual.position = Vector3(0, 0.25, 0)
	add_child(visual)
	var col := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = Vector3(0.12, 0.6, 0.12)
	col.shape = shape
	col.position = Vector3(0, 0.3, 0)
	add_child(col)
	var light := FlickerLight.new()
	light.light_color = Color(1.0, 0.62, 0.3)
	light.base_energy = 2.4
	light.omni_range = 10.0
	light.omni_attenuation = 1.4
	light.position = Vector3(0, 0.65, 0)
	add_child(light)


func pickup_id() -> String:
	return "torch"


func pickup_count() -> int:
	return 1


func display_name() -> String:
	return ItemDB.text("item_torch")
