extends SceneTree

func _initialize() -> void:
	var scene := load("res://scenes/asset_library.tscn")
	var inst: Node = scene.instantiate()
	get_root().add_child(inst)
	await process_frame
	await process_frame
	print("models=", inst._model_paths.size())
	print("scenes=", inst._scene_paths.size())
	print("sources=", inst._source_paths.size())
	print("preview_children=", inst._preview_root.get_child_count())
	print("summary=", inst._status.text.replace("\n", " | "))

	for i in inst._scene_kinds.size():
		print("scene ", i, " kind=", inst._scene_kinds[i], " file=", inst._scene_paths[i].get_file())
	print("play_disabled_initial=", inst._play_scene_button.disabled)

	for i in inst._scene_kinds.size():
		if inst._scene_kinds[i] == "level":
			inst._on_scene_selected(i)
			print("level_play_disabled=", inst._play_scene_button.disabled)
			break

	inst.queue_free()
	quit()