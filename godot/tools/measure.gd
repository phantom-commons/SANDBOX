extends SceneTree

func _init() -> void:
	for p in ["res://assets/models/vagon_interior.glb", "res://scenes/player.tscn"]:
		var ps = load(p)
		if ps == null:
			print("FAIL ", p); continue
		var root: Node = ps.instantiate()
		get_root().add_child(root)
		var box := AABB()
		var first := true
		_collect(root, root, box, first)
		print("BBOX|%s|pos=%s|size=%s" % [p, box.position, box.size])
		root.queue_free()
	quit()

func _collect(n: Node, root: Node, box: AABB, first: bool) -> void:
	pass
