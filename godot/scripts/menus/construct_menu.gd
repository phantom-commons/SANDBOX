extends CanvasLayer

## Dev panel for the Construct: pull .glb files onto the white plane, switch
## between real size and a 2 m display fit, toggle the black-edge outline, and
## jump to the asset library (levels) or the main menu.

const AssetLibraryUI = preload("res://scripts/menus/asset_library.gd")

var _room: ConstructRoom
var _panel: PanelContainer
var _model_list: ItemList
var _model_paths: Array[String] = []
var _status_label: Label
var _current_model_path := ""
var _real_scale_check: CheckBox
var _outline_check: CheckBox


func _ready() -> void:
	layer = 10
	_room = get_parent() as ConstructRoom
	_build_panel()
	# Children get _ready() before the room itself, so refresh next frame
	# once ConstructRoom has built its dynamic roots.
	call_deferred("_refresh_status", "Construct ready. Pull a model onto the plane.")
	# The camera rig follows the pulled model and has its own touch/mouse
	# joysticks. H toggles this panel.
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.is_key_pressed() and event.physical_keycode == KEY_H:
		_panel.visible = not _panel.visible
		if _panel.visible:
			Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		get_viewport().set_input_as_handled()


func _build_panel() -> void:
	_panel = PanelContainer.new()
	_panel.name = "ConstructPanel"
	_panel.set_anchors_preset(Control.PRESET_TOP_LEFT)
	_panel.offset_left = 16.0
	_panel.offset_top = 16.0
	_panel.offset_right = 380.0
	_panel.offset_bottom = 640.0
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.96, 0.97, 0.98, 0.92)
	style.border_color = Color(0.25, 0.28, 0.30, 0.9)
	style.set_border_width_all(1)
	style.set_corner_radius_all(8)
	style.content_margin_left = 16.0
	style.content_margin_top = 12.0
	style.content_margin_right = 16.0
	style.content_margin_bottom = 12.0
	_panel.add_theme_stylebox_override("panel", style)
	add_child(_panel)

	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 8)
	_panel.add_child(box)

	var scroll := ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	box.add_child(scroll)

	var content := VBoxContainer.new()
	content.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	content.add_theme_constant_override("separation", 8)
	scroll.add_child(content)

	content.add_child(_make_title("CONSTRUCT — 1M GRID", 20, Color(0.16, 0.20, 0.22)))
	content.add_child(_make_note("Pull a .glb onto the plane. The grid is 1 m; darker lines every 10 m."))

	_model_list = ItemList.new()
	_model_list.custom_minimum_size = Vector2(320.0, 150.0)
	_model_list.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_model_list.item_activated.connect(_on_model_activated)
	_model_list.add_theme_color_override("font_color", Color(0.86, 0.90, 0.93))
	_model_list.add_theme_color_override("font_selected_color", Color(1, 1, 1))
	_model_list.add_theme_color_override("font_hovered_color", Color(1, 1, 1))
	content.add_child(_model_list)
	_populate_models()

	content.add_child(_make_button("Pull Selected Model", _on_pull_model_pressed))
	content.add_child(_make_button("Fit to 2 m (display)", _on_fit_pressed))

	_real_scale_check = _make_check("Real scale", _on_real_scale_toggled, true)
	content.add_child(_real_scale_check)
	_outline_check = _make_check("Outline: black edges", _on_outline_toggled, true)
	content.add_child(_outline_check)

	content.add_child(_make_button("Clear", _on_clear_pressed))

	content.add_child(_make_button("Levels (Asset Library)", _on_levels_pressed))
	content.add_child(_make_button("Back to Main Menu", _on_back_to_menu_pressed))

	_status_label = _make_note("")
	content.add_child(_status_label)


func _populate_models() -> void:
	_model_list.clear()
	_model_paths.clear()
	var models := SceneCatalog.list_models()
	for entry in models:
		var index := _model_list.add_item(str(entry["name"]))
		_model_list.set_item_metadata(index, str(entry["path"]))
		_model_paths.append(str(entry["path"]))
	if models.size() > 0:
		_model_list.select(0)


func _refresh_status(message: String) -> void:
	var spawned := 0 if _room == null else _room.get_spawned_count()
	var size_text := ""
	if _room != null and _room.get_last_model_size().length() > 0.01:
		var s := _room.get_last_model_size()
		size_text = "\nReal size: %.3f × %.3f × %.3f m" % [s.x, s.y, s.z]
	_status_label.text = "%s\nSpawned in room: %d%s" % [message, spawned, size_text]


func _on_pull_model_pressed() -> void:
	var selected := _model_list.get_selected_items()
	var index := selected[0] if selected.size() > 0 else 0
	if index < 0 or index >= _model_paths.size():
		_refresh_status("No model selected.")
		return
	_current_model_path = _model_paths[index]
	if _room.spawn_selected_prop(_current_model_path, _real_scale_check.button_pressed):
		_refresh_status("Pulled in: %s" % _current_model_path.get_file())
	else:
		_refresh_status("Could not load or no mesh: %s" % _current_model_path)


func _on_model_activated(_index: int) -> void:
	_on_pull_model_pressed()


func _on_fit_pressed() -> void:
	if _current_model_path.is_empty():
		_refresh_status("Pull a model first.")
		return
	if _room.spawn_selected_prop(_current_model_path, false):
		_refresh_status("Fitted to 2 m for display. Real size is still shown.")
	else:
		_refresh_status("Could not load or no mesh: %s" % _current_model_path)


func _on_real_scale_toggled(checked: bool) -> void:
	if _current_model_path.is_empty():
		_refresh_status("Real scale ready. Pull a model to see its size.")
		return
	if _room.spawn_selected_prop(_current_model_path, checked):
		_refresh_status("Model set to %s." % ("real scale" if checked else "fitted to 2 m"))
	else:
		_refresh_status("Could not load or no mesh: %s" % _current_model_path)


func _on_outline_toggled(enabled: bool) -> void:
	if _room != null:
		_room.set_outline_enabled(enabled)
	_refresh_status("Outline %s." % ("on" if enabled else "off"))


func _on_clear_pressed() -> void:
	_room.clear_spawned()
	_current_model_path = ""
	_refresh_status("Cleared the plane.")


func _on_levels_pressed() -> void:
	MenuSettings.save_settings()
	get_tree().paused = false
	Game.menu_open = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	AssetLibraryUI.open_tab = 1
	get_tree().change_scene_to_file("res://scenes/asset_library.tscn")


func _on_back_to_menu_pressed() -> void:
	MenuSettings.save_settings()
	get_tree().paused = false
	Game.menu_open = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	get_tree().change_scene_to_file("res://scenes/main_menu.tscn")


func _make_title(text: String, size: int, color: Color) -> Label:
	var label := Label.new()
	label.text = text
	label.add_theme_font_size_override("font_size", size)
	label.add_theme_color_override("font_color", color)
	return label


func _make_note(text: String, color := Color(0.32, 0.36, 0.39)) -> Label:
	var label := Label.new()
	label.text = text
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.add_theme_font_size_override("font_size", 13)
	label.add_theme_color_override("font_color", color)
	return label


func _make_check(text: String, callback: Callable, checked: bool = false) -> CheckBox:
	var check := CheckBox.new()
	check.text = text
	check.button_pressed = checked
	check.toggled.connect(callback)
	# The panel is light; the default theme font is white, so make the labels
	# and the check mark readable on the panel background.
	check.add_theme_color_override("font_color", Color(0.10, 0.13, 0.15))
	check.add_theme_color_override("font_hover_color", Color(0.05, 0.08, 0.10))
	check.add_theme_color_override("font_pressed_color", Color(0.05, 0.08, 0.10))
	check.add_theme_color_override("font_focus_color", Color(0.10, 0.13, 0.15))
	return check


func _make_button(text: String, callback: Callable) -> Button:
	var button := Button.new()
	button.text = text
	button.custom_minimum_size = Vector2(0.0, 36.0)
	button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	button.focus_mode = Control.FOCUS_ALL
	button.pressed.connect(callback)
	return button
