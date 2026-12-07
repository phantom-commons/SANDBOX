class_name FlickerLight
extends OmniLight3D
## Omni light with a fire-like flicker. Set flicker to 0 for a steady light.

@export var base_energy := 2.0
@export var flicker := 0.25

var _t := randf() * 100.0


func _process(delta: float) -> void:
	_t += delta
	var n := sin(_t * 13.0) * 0.5 + sin(_t * 7.3 + 1.7) * 0.3 + sin(_t * 23.1) * 0.2
	light_energy = base_energy * (1.0 + flicker * n)
