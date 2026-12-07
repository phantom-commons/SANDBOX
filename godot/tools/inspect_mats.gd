extends SceneTree

func _init() -> void:
	var ps := load("res://assets/models/vagon_interior.glb")
	var root: Node = ps.instantiate()
	get_root().add_child(root)
	var seen := {}
	_walk(root, seen)
	quit()


func _walk(n: Node, seen: Dictionary) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		for s in mi.mesh.get_surface_count():
			var m := mi.mesh.surface_get_material(s) as BaseMaterial3D
			if m == null or seen.has(m.resource_name):
				continue
			seen[m.resource_name] = true
			print("MAT|%s|albedo=%s|emission_on=%s|emission=%s|energy=%.2f|rough=%.2f|metal=%.2f|transparency=%d|double=%s" % [
				m.resource_name, m.albedo_color, m.emission_enabled, m.emission,
				m.emission_energy_multiplier, m.roughness, m.metallic, m.transparency,
				str(m.cull_mode)])
	for c in n.get_children():
		_walk(c, seen)
