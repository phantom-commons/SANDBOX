extends Node
## Dev helper: renders the vagon scene to a PNG and quits.
## SHOT_PATH  absolute output path
## SHOT_CAM   "x,y,z,pitch,yaw"  (optional debug camera)

func _ready() -> void:
	var path := OS.get_environment("SHOT_PATH")
	if path.is_empty():
		path = "user://shot.png"

	var cam_spec := OS.get_environment("SHOT_CAM")
	if not cam_spec.is_empty():
		var p := cam_spec.split(",")
		if p.size() >= 5:
			var cam := Camera3D.new()
			cam.fov = 75.0
			cam.near = 0.05
			add_child(cam)
			cam.global_position = Vector3(float(p[0]), float(p[1]), float(p[2]))
			cam.rotation_degrees = Vector3(float(p[3]), float(p[4]), 0.0)
			cam.make_current()

	await get_tree().create_timer(2.0).timeout
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	var err := img.save_png(path)
	print("SHOT_SAVED err=%d path=%s size=%s" % [err, path, str(img.get_size())])
	get_tree().quit()
