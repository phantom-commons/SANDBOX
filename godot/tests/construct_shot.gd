extends Node

# One-off: load the Construct, wait for it to settle, capture the viewport,
# and quit. Used to visually verify the joystick UI and the 1 m grid.

func _ready() -> void:
	var room: Node = load("res://scenes/construct.tscn").instantiate()
	add_child(room)
	await get_tree().create_timer(2.0).timeout
	await RenderingServer.frame_post_draw

	var camera := room.get_node_or_null("CameraRig") as Node3D
	if camera != null:
		for child in camera.get_children():
			if child is CanvasLayer:
				print("CAM_UI=", child.get_class(), " NAME=", child.name, " LAYER=", child.layer, " VISIBLE=", child.visible)
				for gc in child.get_children():
					print("  GC=", gc.get_class(), " NAME=", gc.name, " RECT=", gc.get_global_rect(), " VISIBLE=", gc.visible, " MOUSE=", gc.mouse_filter)

	var cam := room.get_node_or_null("CameraRig/Camera") as Camera3D
	if cam != null:
		print("SHOT_CAM=", cam.global_position)
		print("SHOT_TARGET=", room.camera._target_center)
		print("SHOT_SCREEN=", cam.unproject_position(room.camera._target_center))
		print("SHOT_MODEL=", room.camera.target.global_position if room.camera.target != null else null)
		print("SHOT_MODEL_VISIBLE=", room.camera.target.visible if room.camera.target != null else null)
	var img := get_viewport().get_texture().get_image()
	var path := "res://construct_shot.png"
	var err := img.save_png(path)
	print("SHOT_PATH=", ProjectSettings.globalize_path(path))
	print("SHOT_ERR=", err)
	get_tree().quit()