extends SceneTree

func _init() -> void:
	var ps = load("res://scenes/vagon/vagon_interior.tscn")
	var root: Node = ps.instantiate()
	get_root().add_child(root)
	await process_frame
	await process_frame
	for name in ["Station", "Vagon"]:
		var n: Node = root.get_node_or_null(name)
		if n == null:
			print("MISSING ", name)
			continue
		var box := _aabb(n)
		print("AABB|%s|pos=%s|size=%s" % [name, box.position, box.size])
	var st: Node = root.get_node_or_null("Station")
	if st:
		for c in st.get_children():
			if c is MeshInstance3D:
				var mi := c as MeshInstance3D
				var b: AABB = mi.global_transform * mi.get_aabb()
				print("STA|%s|pos=%s|size=%s" % [c.name, b.position, b.size])
	quit()

func _aabb(n: Node) -> AABB:
	var box := AABB()
	var first := true
	var stack: Array = [n]
	while not stack.is_empty():
		var cur: Node = stack.pop_back()
		if cur is MeshInstance3D:
			var mi := cur as MeshInstance3D
			var b: AABB = mi.global_transform * mi.get_aabb()
			if first:
				box = b
				first = false
			else:
				box = box.merge(b)
		for ch in cur.get_children():
			stack.append(ch)
	return box
