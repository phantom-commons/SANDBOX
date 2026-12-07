class_name SceneCatalog
extends RefCounted

## Runtime catalog of loadable .tscn scenes and .glb models inside this
## project. The level selector (main menu and Construct) reads from here
## instead of hard-coding paths, so scenes and models dropped into
## res://scenes or res://assets/models appear without editing menu code.


static func list_scenes(root_path: String = "res://scenes") -> Array:
	var result: Array = []
	_collect_files(root_path, ".tscn", result)
	for entry in result:
		entry["kind"] = classify_scene(str(entry["path"]))
	result.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return str(a["path"]) < str(b["path"]))
	return result


static func list_models(root_path: String = "res://assets/models") -> Array:
	var result: Array = []
	_collect_files(root_path, ".glb", result)
	for entry in result:
		entry["kind"] = "model"
	result.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return str(a["path"]) < str(b["path"]))
	return result


static func classify_scene(path: String) -> String:
	var lower := path.to_lower()
	if lower.contains("main_menu") or lower.ends_with("_menu.tscn") or lower.contains("/menus/"):
		return "menu"
	if lower.contains("player"):
		return "player"
	if lower.contains("hud"):
		return "hud"
	if lower.contains("construct"):
		return "construct"
	if lower.ends_with("main.tscn") or lower.contains("/levels/") or lower.contains("/vagon/"):
		return "level"
	return "scene"


static func _collect_files(dir_path: String, extension: String, result: Array) -> void:
	var dir := DirAccess.open(dir_path)
	if dir == null:
		return
	dir.list_dir_begin()
	var file_name := dir.get_next()
	while file_name != "":
		if file_name != "." and file_name != "..":
			var full_path := dir_path.rstrip("/") + "/" + file_name
			if dir.current_is_dir():
				if file_name != "_corruptos" and file_name != ".godot":
					_collect_files(full_path, extension, result)
			elif file_name.to_lower().ends_with(extension):
				result.append({
					"path": full_path,
					"name": file_name.trim_suffix(extension),
					"loadable": ResourceLoader.exists(full_path),
				})
		file_name = dir.get_next()
	dir.list_dir_end()
