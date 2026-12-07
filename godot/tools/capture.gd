extends SceneTree
## Dev tool: capture a gameplay screenshot without opening the editor.
## Run: Godot --path <project> --script res://tools/capture.gd
## Optional: append  -- <output.png>  to choose the output file (default: user://sandbox_capture.png).

const DEFAULT_OUTPUT := "user://sandbox_capture.png"


func _initialize() -> void:
	var world = load("res://scenes/main.tscn").instantiate()
	root.add_child(world)
	_capture.call_deferred()


func _capture() -> void:
	for _i in range(4):
		await process_frame
	var args := OS.get_cmdline_user_args()
	var output: String = args[0] if args.size() > 0 else DEFAULT_OUTPUT
	var player := root.get_tree().get_first_node_in_group("player") as Node3D
	if player != null and args.size() >= 5:
		player.position = Vector3(float(args[1]), float(args[2]), float(args[3]))
		player.rotation.y = deg_to_rad(float(args[4]))
	if args.size() >= 7:
		player.set("pitch", deg_to_rad(float(args[6])))
	if args.size() >= 6:
		root.get_node("Game").time_of_day = float(args[5])
	for _i in range(40):
		await process_frame
	for _i in range(4):
		await process_frame
	var image := root.get_texture().get_image()
	image.save_png(output)
	print("[Sandbox] Capture saved to ", output)
	quit()
