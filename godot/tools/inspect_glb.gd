extends SceneTree

func _init() -> void:
	var ps := load("res://assets/models/vagon_interior.glb")
	if ps == null:
		print("LOAD_FAILED")
		quit()
		return
	var root: Node = ps.instantiate()
	get_root().add_child(root)
	_dump(root, 0)
	print("DONE")
	quit()


func _dump(n: Node, depth: int) -> void:
	var pad := "  ".repeat(depth)
	var extra := ""
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		var aabb := mi.get_aabb()
		var mat_names: Array[String] = []
		for s in mi.mesh.get_surface_count():
			var m := mi.mesh.surface_get_material(s)
			mat_names.append(m.resource_name if m else "none")
		extra = " aabb=%s..%s mats=%s" % [aabb.position, aabb.end, str(mat_names)]
	elif n is OmniLight3D or n is SpotLight3D:
		extra = " light"
	print("%s%s (%s)%s" % [pad, n.name, n.get_class(), extra])
	for c in n.get_children():
		_dump(c, depth + 1)
