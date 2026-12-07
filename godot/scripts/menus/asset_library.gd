extends Control

## Simple asset library: models, scenes and Blender source files.
## Models preview in a SubViewport; scenes can be played; .blend files are
## listed as source only because Godot cannot open them.

const MODELS_DIR := "res://assets/models"
const SCENES_DIR := "res://scenes"

static var open_tab := 0

var _preview_container: SubViewportContainer
var _preview_viewport: SubViewport
var _preview_root: Node3D
var _camera: Camera3D

var _status: Label
var _model_list: ItemList
var _scene_list: ItemList
var _source_list: ItemList
var _play_scene_button: Button
var _open_folder_button: Button

var _model_paths: Array[String] = []
var _scene_paths: Array[String] = []
var _scene_kinds: Array[String] = []
var _source_paths: Array[String] = []
var _selected_source_path := ""
var _tabs: TabContainer


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	_build_ui()
	_tabs.current_tab = open_tab
	open_tab = 0
	_setup_preview()
	_refresh_all()
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


func _build_ui() -> void:
	var background := ColorRect.new()
	background.set_anchors_preset(Control.PRESET_FULL_RECT)
	background.color = Color(0.04, 0.06, 0.09)
	add_child(background)

	var margin := MarginContainer.new()
	margin.set_anchors_preset(Control.PRESET_FULL_RECT)
	margin.add_theme_constant_override("margin_left", 16)
	margin.add_theme_constant_override("margin_top", 16)
	margin.add_theme_constant_override("margin_right", 16)
	margin.add_theme_constant_override("margin_bottom", 16)
	add_child(margin)

	var main := HBoxContainer.new()
	main.add_theme_constant_override("separation", 12)
	margin.add_child(main)

	var left := VBoxContainer.new()
	left.custom_minimum_size = Vector2(360, 0)
	left.size_flags_horizontal = Control.SIZE_FILL
	left.add_theme_constant_override("separation", 8)
	main.add_child(left)

	left.add_child(_title("ASSET LIBRARY", 24))
	left.add_child(_note("Models preview in the 3D view. Scenes can be played. Blender files are source only."))

	var top_row := HBoxContainer.new()
	top_row.add_theme_constant_override("separation", 8)
	top_row.add_child(_button("Refresh", _refresh_all))
	top_row.add_child(_button("Back to Menu", _back_to_menu))
	left.add_child(top_row)

	var tabs := TabContainer.new()
	_tabs = tabs
	tabs.size_flags_vertical = Control.SIZE_EXPAND_FILL
	left.add_child(tabs)

	var models_page := _make_page()
	_model_list = ItemList.new()
	_model_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_model_list.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_model_list.item_selected.connect(_on_model_selected)
	models_page.add_child(_model_list)
	tabs.add_child(models_page)
	tabs.set_tab_title(tabs.get_tab_count() - 1, "Models")

	var scenes_page := _make_page()
	_scene_list = ItemList.new()
	_scene_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_scene_list.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_scene_list.item_selected.connect(_on_scene_selected)
	scenes_page.add_child(_scene_list)

	_play_scene_button = _button("Play Scene", _on_play_scene_pressed)
	_play_scene_button.disabled = true
	scenes_page.add_child(_play_scene_button)
	tabs.add_child(scenes_page)
	tabs.set_tab_title(tabs.get_tab_count() - 1, "Scenes")

	var sources_page := _make_page()
	_source_list = ItemList.new()
	_source_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_source_list.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_source_list.item_selected.connect(_on_source_selected)
	sources_page.add_child(_source_list)

	_open_folder_button = _button("Open Blender Folder", _on_open_folder_pressed)
	_open_folder_button.disabled = true
	sources_page.add_child(_open_folder_button)
	tabs.add_child(sources_page)
	tabs.set_tab_title(tabs.get_tab_count() - 1, "Sources")

	_status = _note("", 0.7)
	left.add_child(_status)

	var preview_holder := VBoxContainer.new()
	preview_holder.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	preview_holder.add_theme_constant_override("separation", 6)
	main.add_child(preview_holder)

	_preview_container = SubViewportContainer.new()
	_preview_container.stretch = true
	_preview_container.custom_minimum_size = Vector2(640, 480)
	_preview_container.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_preview_container.size_flags_vertical = Control.SIZE_EXPAND_FILL
	preview_holder.add_child(_preview_container)

	preview_holder.add_child(_note("3D preview appears here when you select a model.", 0.6))


func _make_page() -> VBoxContainer:
	var page := VBoxContainer.new()
	page.add_theme_constant_override("separation", 8)
	return page


func _setup_preview() -> void:
	_preview_viewport = SubViewport.new()
	_preview_viewport.size = Vector2i(800, 600)
	_preview_viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	_preview_container.add_child(_preview_viewport)

	_preview_root = Node3D.new()
	_preview_root.name = "PreviewRoot"
	_preview_viewport.add_child(_preview_root)

	var environment := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.06, 0.08, 0.11)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.80, 0.85, 0.90)
	env.ambient_light_energy = 0.9
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	environment.environment = env
	_preview_viewport.add_child(environment)

	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, -30, 0)
	sun.light_energy = 1.2
	_preview_viewport.add_child(sun)

	_camera = Camera3D.new()
	_camera.position = Vector3(0, 1.5, 4)
	_camera.current = true
	_preview_viewport.add_child(_camera)


func _refresh_all() -> void:
	_refresh_models()
	_refresh_scenes()
	_refresh_sources()
	_status.text = "Loaded: %d models, %d scenes, %d Blender sources." % [
		_model_paths.size(), _scene_paths.size(), _source_paths.size()
	]


func _refresh_models() -> void:
	_model_list.clear()
	_model_paths.clear()
	for entry in SceneCatalog.list_models(MODELS_DIR):
		_model_list.add_item(str(entry["name"]))
		_model_paths.append(str(entry["path"]))
	if not _model_paths.is_empty():
		_model_list.select(0)
		_on_model_selected(0)


func _refresh_scenes() -> void:
	_scene_list.clear()
	_scene_paths.clear()
	_scene_kinds.clear()
	for entry in SceneCatalog.list_scenes(SCENES_DIR):
		var path := str(entry["path"])
		if path == "res://scenes/asset_library.tscn":
			continue
		var kind := str(entry.get("kind", "scene"))
		var label := str(entry["name"])
		if kind != "scene":
			label += "  (%s)" % kind
		_scene_list.add_item(label)
		_scene_paths.append(path)
		_scene_kinds.append(kind)
	if not _scene_paths.is_empty():
		_scene_list.select(0)
		_on_scene_selected(0)


func _refresh_sources() -> void:
	_source_list.clear()
	_source_paths.clear()
	_selected_source_path = ""

	var sources_dir := ProjectSettings.globalize_path("res://../blender/imports").simplify_path()
	var dir := DirAccess.open(sources_dir)
	if dir == null:
		_source_list.add_item("blender/imports not found")
		_open_folder_button.disabled = true
		return

	dir.list_dir_begin()
	var files: Array[String] = []
	var file_name := dir.get_next()
	while file_name != "":
		if file_name != "." and file_name != ".." and file_name.to_lower().ends_with(".blend"):
			files.append(file_name)
		file_name = dir.get_next()
	dir.list_dir_end()
	files.sort()

	for file in files:
		var full_path := sources_dir.path_join(file)
		_source_list.add_item("%s  (%s)" % [file, _format_size(_file_size(full_path))])
		_source_paths.append(full_path)

	if not _source_paths.is_empty():
		_source_list.select(0)
		_on_source_selected(0)
	else:
		_source_list.add_item("No .blend files found")
		_open_folder_button.disabled = true


func _on_model_selected(index: int) -> void:
	if index < 0 or index >= _model_paths.size():
		return
	var path := _model_paths[index]
	_clear_preview()

	var instance := ModelGallery.instantiate_path(path)
	if instance == null:
		_status.text = "Could not load: %s" % path
		return

	_preview_root.add_child(instance)
	_fit_camera(instance)
	_status.text = "%s\n%s" % [path.get_file(), path]


func _on_scene_selected(index: int) -> void:
	if index < 0 or index >= _scene_paths.size():
		return
	var path := _scene_paths[index]
	var kind := _scene_kinds[index]
	var playable := kind in ["level", "scene"]
	_play_scene_button.disabled = not playable
	_status.text = "%s\n%s\n%s" % [
		path.get_file(),
		path,
		"Playable" if playable else "Not a playable level (menu/player/HUD/construct)"
	]


func _on_source_selected(index: int) -> void:
	if index < 0 or index >= _source_paths.size():
		return
	_selected_source_path = _source_paths[index]
	_open_folder_button.disabled = false
	_status.text = "%s\nSource only: Godot cannot preview .blend files." % _selected_source_path.get_file()


func _back_to_menu() -> void:
	get_tree().paused = false
	Game.menu_open = false
	get_tree().change_scene_to_file("res://scenes/main_menu.tscn")


func _on_play_scene_pressed() -> void:
	var selected := _scene_list.get_selected_items()
	if selected.is_empty():
		return
	var path := _scene_paths[selected[0]]
	get_tree().paused = false
	Game.menu_open = false
	get_tree().change_scene_to_file(path)


func _on_open_folder_pressed() -> void:
	if _selected_source_path.is_empty():
		return
	OS.shell_open(_selected_source_path.get_base_dir())


func _clear_preview() -> void:
	for child in _preview_root.get_children():
		_preview_root.remove_child(child)
		child.free()


func _fit_camera(instance: Node3D) -> void:
	var bounds := ModelGallery.bounds_of(instance)
	if bounds.size.length() <= 0.0001:
		_camera.position = Vector3(0, 1, 3)
		_camera.look_at(Vector3.ZERO, Vector3.UP)
		return

	var center := bounds.get_center()
	var max_dim := maxf(bounds.size.x, maxf(bounds.size.y, bounds.size.z))
	var distance := maxf(max_dim * 3.0, 1.5)
	_camera.position = center + Vector3(0, max_dim * 0.5, distance)
	_camera.look_at(center, Vector3.UP)


func _file_size(path: String) -> int:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return 0
	var size := file.get_length()
	file.close()
	return size


func _format_size(bytes: int) -> String:
	if bytes >= 1024 * 1024:
		return "%.1f MB" % (float(bytes) / 1024.0 / 1024.0)
	if bytes >= 1024:
		return "%.0f KB" % (float(bytes) / 1024.0)
	return "%d B" % bytes


func _button(text: String, callback: Callable) -> Button:
	var button := Button.new()
	button.text = text
	button.pressed.connect(callback)
	return button


func _title(text: String, size: int) -> Label:
	var label := Label.new()
	label.text = text
	label.add_theme_font_size_override("font_size", size)
	label.add_theme_color_override("font_color", Color(0.90, 0.94, 1.0))
	return label


func _note(text: String, alpha := 0.75) -> Label:
	var label := Label.new()
	label.text = text
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.add_theme_font_size_override("font_size", 13)
	label.add_theme_color_override("font_color", Color(0.70, 0.78, 0.90, alpha))
	return label