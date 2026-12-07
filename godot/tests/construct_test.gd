extends SceneTree

func _initialize() -> void:
	var room := ConstructRoom.new()
	root.add_child(room)
	await process_frame

	print("initial_spawned=", room.get_spawned_count())
	print("initial_size=", room.get_last_model_size())
	print("camera=", room.camera != null)
	if room.camera != null and room.camera.camera != null:
		print("camera_current=", room.camera.camera.is_current())
		print("camera_pos=", room.camera.camera.global_position)
		print("camera_target=", room.camera.target != null)
	for i in range(10):
		await process_frame
	print("camera_pos2=", room.camera.camera.global_position)
	print("target_center=", room.camera._target_center)
	print("distance=", room.camera.distance)
	if room.camera.target != null:
		print("target_node=", room.camera.target.name)
		print("target_global=", room.camera.target.global_position)
		print("target_unproject=", room.camera.camera.unproject_position(room.camera._target_center))
		print("origin_unproject=", room.camera.camera.unproject_position(room.camera.target.global_position))
		print("target_bounds=", ModelGallery.bounds_of(room.camera.target))
		var tb := ModelGallery.bounds_of(room.camera.target)
		for label in ["min", "max"]:
			var local := tb.position if label == "min" else tb.position + tb.size
			var world := room.camera.target.global_transform * local
			print("corner_", label, " world=", world, " screen=", room.camera.camera.unproject_position(world))
		print("camera_basis=", room.camera.camera.global_basis)

	var left_rect: Rect2 = room.camera._left_base.get_global_rect()
	var right_rect: Rect2 = room.camera._right_base.get_global_rect()
	print("joy_rects=", left_rect.size, right_rect.size)
	var left_center := left_rect.position + left_rect.size * 0.5
	var touch := InputEventScreenTouch.new()
	touch.index = 0
	touch.pressed = true
	touch.position = left_center
	room.camera._input(touch)
	var drag := InputEventScreenDrag.new()
	drag.index = 0
	drag.position = left_center + Vector2(120, 0)
	room.camera._input(drag)
	var yaw_before := room.camera.target_yaw
	for i in range(30):
		await process_frame
	print("yaw_before=", yaw_before, "yaw_after=", room.camera.target_yaw)
	var release := InputEventScreenTouch.new()
	release.index = 0
	release.pressed = false
	room.camera._input(release)

	var right_center := right_rect.position + right_rect.size * 0.5
	var touch2 := InputEventScreenTouch.new()
	touch2.index = 1
	touch2.pressed = true
	touch2.position = right_center
	room.camera._input(touch2)
	var drag2 := InputEventScreenDrag.new()
	drag2.index = 1
	drag2.position = right_center + Vector2(0, 80)
	room.camera._input(drag2)
	var dist_before := room.camera.target_distance
	for i in range(30):
		await process_frame
	print("dist_before=", dist_before, "dist_after=", room.camera.target_distance)
	var release2 := InputEventScreenTouch.new()
	release2.index = 1
	release2.pressed = false
	room.camera._input(release2)

	var teapot := "res://assets/models/TeapotHero60.glb"
	print("real_ok=", room.spawn_selected_prop(teapot, true), "size=", room.get_last_model_size())
	print("fit_ok=", room.spawn_selected_prop(teapot, false), "size=", room.get_last_model_size())

	var broken := "res://assets/models/Copa_TinselAlpha.glb"
	print("broken_ok=", room.spawn_selected_prop(broken, true), "size=", room.get_last_model_size())

	room.clear_spawned()
	print("after_clear=", room.get_spawned_count())

	var outline_found := false
	for child in room.get_children():
		if child is CanvasLayer:
			for rect in child.get_children():
				if rect.name == "OutlineFilter":
					outline_found = true
	print("outline_filter=", outline_found)
	quit()
