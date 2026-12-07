extends Control

## Main menu: Play, level selector (.tscn), world seed, character,
## options, dev tools (godmode) and the Construct white room.
## The UI is built in _ready() so main_menu.tscn stays a minimal root,
## following the pattern of the Forest_Organized menu this was adapted
## from. All source strings are English; the Options language toggle
## still goes through the I18n autoload for the in-game HUD.

const TEXT_COLOR := Color(0.90, 0.94, 1.0, 1.0)
const MUTED_COLOR := Color(0.70, 0.78, 0.90, 0.85)
const ACCENT_COLOR := Color(0.45, 0.80, 0.65, 1.0)

const ACCENTS: Array = [
	{"name": "Moss", "color": Color(0.45, 0.80, 0.65)},
	{"name": "Cyan", "color": Color(0.45, 0.90, 1.0)},
	{"name": "Amber", "color": Color(1.0, 0.78, 0.38)},
	{"name": "Rose", "color": Color(1.0, 0.60, 0.72)},
	{"name": "Moon", "color": Color(0.86, 0.92, 1.0)},
]
const LANTERNS: Array = [
	{"name": "Amber", "color": Color(1.0, 0.88, 0.65)},
	{"name": "Cyan", "color": Color(0.42, 0.90, 1.0)},
	{"name": "Violet", "color": Color(0.78, 0.58, 1.0)},
	{"name": "Moon", "color": Color(1.0, 0.94, 0.76)},
]

var _main_box: VBoxContainer
var _play_button: Button
var _options_panel: PanelContainer
var _level_panel: PanelContainer
var _seed_panel: PanelContainer
var _character_panel: PanelContainer
var _dev_panel: PanelContainer

var _level_list: ItemList
var _level_paths: Array[String] = []

var _seed_edit: LineEdit
var _seed_info: Label

var _profile: CharacterProfile
var _name_edit: LineEdit
var _accent_option: OptionButton
var _lantern_option: OptionButton
var _fov_slider: HSlider
var _character_sensitivity_slider: HSlider
var _speed_slider: HSlider

var _sensitivity_slider: HSlider
var _invert_check: CheckButton
var _volume_slider: HSlider
var _music_slider: HSlider
var _sfx_slider: HSlider
var _fullscreen_check: CheckButton
var _vsync_check: CheckButton
var _language_option: OptionButton

var _godmode_check: CheckButton
var _time_scale_slider: HSlider
var _dev_info: Label


func _ready() -> void:
	MenuSettings.load_settings()
	_profile = CharacterProfile.load_or_create()
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	set_anchors_preset(Control.PRESET_FULL_RECT)
	_build_background()
	_build_main_menu()
	_build_level_panel()
	_build_seed_panel()
	_build_character_panel()
	_build_options()
	_build_dev_panel()
	_play_button.call_deferred("grab_focus")


func _build_background() -> void:
	var background := ColorRect.new()
	background.name = "Background"
	background.set_anchors_preset(Control.PRESET_FULL_RECT)
	background.color = Color(0.035, 0.055, 0.085, 1.0)
	add_child(background)

	var glow := ColorRect.new()
	glow.name = "Glow"
	glow.set_anchors_preset(Control.PRESET_CENTER)
	glow.offset_left = -460.0
	glow.offset_top = -340.0
	glow.offset_right = 460.0
	glow.offset_bottom = 340.0
	glow.color = Color(0.08, 0.16, 0.14, 0.45)
	add_child(glow)


func _build_main_menu() -> void:
	_main_box = VBoxContainer.new()
	_main_box.name = "MainMenu"
	_main_box.set_anchors_preset(Control.PRESET_CENTER)
	_main_box.offset_left = -240.0
	_main_box.offset_top = -300.0
	_main_box.offset_right = 240.0
	_main_box.offset_bottom = 290.0
	_main_box.alignment = BoxContainer.ALIGNMENT_CENTER
	_main_box.add_theme_constant_override("separation", 10)
	add_child(_main_box)

	_main_box.add_child(_make_title("SANDBOX", 44, ACCENT_COLOR))
	_main_box.add_child(_make_title("Blender to Godot playground - Godot 4.7", 15, MUTED_COLOR))
	_main_box.add_spacer(true)

	_play_button = _make_button("Play", _on_play_pressed)
	_main_box.add_child(_play_button)
	_main_box.add_child(_make_button("Level Selector", _on_levels_pressed))
	_main_box.add_child(_make_button("World Seed", _on_seed_pressed))
	_main_box.add_child(_make_button("Character", _on_character_pressed))
	_main_box.add_child(_make_button("Options", _on_options_pressed))
	_main_box.add_child(_make_button("Dev Tools", _on_dev_pressed))
	_main_box.add_child(_make_button("Construct (White Room)", _on_construct_pressed))
	_main_box.add_child(_make_button("Asset Library", _on_asset_library_pressed))
	_main_box.add_child(_make_button("Quit", _on_quit_pressed))

	_main_box.add_spacer(true)
	var controls := _make_title(
		"WASD move · SHIFT sprint · SPACE jump · E interact · F flashlight · F1 options · Esc pause",
		13, MUTED_COLOR)
	controls.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_main_box.add_child(controls)


func _make_panel(panel_name: String) -> Array:
	var panel := PanelContainer.new()
	panel.name = panel_name
	panel.set_anchors_preset(Control.PRESET_CENTER)
	panel.offset_left = -310.0
	panel.offset_top = -300.0
	panel.offset_right = 310.0
	panel.offset_bottom = 300.0
	panel.hide()
	add_child(panel)

	var margin := MarginContainer.new()
	margin.set_anchors_preset(Control.PRESET_FULL_RECT)
	margin.add_theme_constant_override("margin_left", 24)
	margin.add_theme_constant_override("margin_top", 20)
	margin.add_theme_constant_override("margin_right", 24)
	margin.add_theme_constant_override("margin_bottom", 20)
	panel.add_child(margin)

	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 10)
	margin.add_child(box)
	return [panel, box]


func _all_panels() -> Array:
	return [_level_panel, _seed_panel, _character_panel, _options_panel, _dev_panel]


func _show_panel(panel: PanelContainer) -> void:
	_main_box.hide()
	for other in _all_panels():
		if other != panel:
			other.hide()
	panel.show()


func _show_main() -> void:
	for panel in _all_panels():
		panel.hide()
	_main_box.show()
	_play_button.call_deferred("grab_focus")


func _any_panel_visible() -> bool:
	for panel in _all_panels():
		if panel.visible:
			return true
	return false


# --- Level selector --------------------------------------------------------


func _build_level_panel() -> void:
	var parts := _make_panel("LevelPanel")
	_level_panel = parts[0]
	var box: VBoxContainer = parts[1]

	box.add_child(_make_title("Level Selector", 26, ACCENT_COLOR))
	box.add_child(_make_title("Every loadable .tscn under res://scenes, found at runtime.", 13, MUTED_COLOR))

	_level_list = ItemList.new()
	_level_list.custom_minimum_size = Vector2(520.0, 220.0)
	_level_list.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_level_list.focus_mode = Control.FOCUS_ALL
	_level_list.item_activated.connect(_on_level_activated)
	box.add_child(_level_list)
	_populate_levels()

	box.add_child(_make_button("Load Selected Level", _on_load_level_pressed))
	box.add_child(_make_button("Back", _on_back_pressed))


func _populate_levels() -> void:
	_level_list.clear()
	_level_paths.clear()
	var scenes := SceneCatalog.list_scenes()
	var main_index := -1
	for entry in scenes:
		var kind := str(entry["kind"])
		if kind == "level" or kind == "construct" or kind == "scene":
			var path := str(entry["path"])
			var index := _level_list.add_item("%s  [%s]" % [str(entry["name"]), kind])
			_level_list.set_item_metadata(index, path)
			_level_paths.append(path)
			if path.ends_with("main.tscn"):
				main_index = index
	if main_index >= 0:
		_level_list.select(main_index)


func _on_levels_pressed() -> void:
	_show_panel(_level_panel)
	_level_list.call_deferred("grab_focus")


func _on_load_level_pressed() -> void:
	_load_level_at(-1)


func _on_level_activated(index: int) -> void:
	_load_level_at(index)


func _load_level_at(index: int) -> void:
	var use_index := index
	if use_index < 0:
		var selected := _level_list.get_selected_items()
		use_index = selected[0] if selected.size() > 0 else 0
	if use_index < 0 or use_index >= _level_paths.size():
		return
	MenuSettings.save_settings()
	_profile.save()
	get_tree().paused = false
	Game.menu_open = false
	var err := get_tree().change_scene_to_file(_level_paths[use_index])
	if err != OK:
		push_warning("MainMenu: could not load %s (error %d)" % [_level_paths[use_index], err])


# --- World seed ------------------------------------------------------------


func _build_seed_panel() -> void:
	var parts := _make_panel("SeedPanel")
	_seed_panel = parts[0]
	var box: VBoxContainer = parts[1]

	box.add_child(_make_title("World Seed", 26, ACCENT_COLOR))
	box.add_child(_make_title(
		"Any word or hex seed. The island terrain and the Construct scatter are generated from it deterministically.",
		13, MUTED_COLOR))

	_seed_edit = LineEdit.new()
	_seed_edit.text = MenuSettings.world_seed
	_seed_edit.custom_minimum_size = Vector2(460.0, 38.0)
	_seed_edit.focus_mode = Control.FOCUS_ALL
	_seed_edit.text_changed.connect(func(_text: String) -> void: _refresh_seed_info())
	box.add_child(_seed_edit)

	_seed_info = _make_title("", 14, MUTED_COLOR)
	_seed_info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	box.add_child(_seed_info)

	box.add_child(_make_button("Random Seed", _on_random_seed_pressed))
	box.add_child(_make_button("Apply Seed", _on_apply_seed_pressed))
	box.add_spacer(true)
	box.add_child(_make_button("Back", _on_back_pressed))
	_refresh_seed_info()


func _island_seed_for(text: String) -> int:
	if text.strip_edges().to_lower() == MenuSettings.DEFAULT_SEED:
		return MenuSettings.DEFAULT_ISLAND_SEED
	return SeedGenerator.seed_to_int(text)


func _refresh_seed_info() -> void:
	if _seed_info == null:
		return
	var text := _seed_edit.text
	var canonical := SeedGenerator.seed_from_text(text)
	var pillars := SeedGenerator.generate_pillars(canonical).size()
	var scatter := SeedGenerator.scatter_positions(canonical, 24, 3.2, 7.2, 1.4).size()
	_seed_info.text = "Canonical seed: %s\nIsland seed: %d\nPreview pillars (20x15): %d\nConstruct scatter points: %d" % [
		canonical, _island_seed_for(text), pillars, scatter]


func _on_seed_pressed() -> void:
	_seed_edit.text = MenuSettings.world_seed
	_refresh_seed_info()
	_show_panel(_seed_panel)
	_seed_edit.call_deferred("grab_focus")


func _on_random_seed_pressed() -> void:
	MenuSettings.world_seed = SeedGenerator.random_seed()
	_seed_edit.text = MenuSettings.world_seed
	MenuSettings.save_settings()
	_refresh_seed_info()


func _on_apply_seed_pressed() -> void:
	MenuSettings.world_seed = _seed_edit.text.strip_edges()
	if MenuSettings.world_seed.is_empty():
		MenuSettings.world_seed = MenuSettings.DEFAULT_SEED
		_seed_edit.text = MenuSettings.world_seed
	MenuSettings.save_settings()
	_refresh_seed_info()


# --- Character -------------------------------------------------------------


func _build_character_panel() -> void:
	var parts := _make_panel("CharacterPanel")
	_character_panel = parts[0]
	var box: VBoxContainer = parts[1]

	box.add_child(_make_title("Character", 26, ACCENT_COLOR))

	_name_edit = LineEdit.new()
	_name_edit.text = _profile.display_name
	_name_edit.custom_minimum_size = Vector2(460.0, 38.0)
	_name_edit.focus_mode = Control.FOCUS_ALL
	_name_edit.text_changed.connect(_on_name_changed)
	box.add_child(_labeled("Display name", _name_edit))

	_accent_option = _make_color_option(_profile.accent_color, ACCENTS)
	_accent_option.item_selected.connect(_on_accent_selected)
	box.add_child(_labeled("Accent colour (Construct avatar)", _accent_option))

	_lantern_option = _make_color_option(_profile.lantern_color, LANTERNS)
	_lantern_option.item_selected.connect(_on_lantern_selected)
	box.add_child(_labeled("Lantern colour", _lantern_option))

	_fov_slider = _make_slider(CharacterProfile.FOV_MIN, CharacterProfile.FOV_MAX, 1.0, _profile.fov)
	_fov_slider.value_changed.connect(_on_fov_changed)
	box.add_child(_labeled("Field of view", _fov_slider))

	_character_sensitivity_slider = _make_slider(
		CharacterProfile.SENSITIVITY_MIN, CharacterProfile.SENSITIVITY_MAX, 0.05,
		_profile.sensitivity_multiplier)
	_character_sensitivity_slider.value_changed.connect(_on_character_sensitivity_changed)
	box.add_child(_labeled("Sensitivity multiplier", _character_sensitivity_slider))

	_speed_slider = _make_slider(CharacterProfile.SPEED_MIN, CharacterProfile.SPEED_MAX, 0.05, _profile.speed_multiplier)
	_speed_slider.value_changed.connect(_on_speed_changed)
	box.add_child(_labeled("Speed multiplier", _speed_slider))

	box.add_spacer(true)
	box.add_child(_make_button("Reset Character", _on_character_reset_pressed))
	box.add_child(_make_button("Back", _on_back_pressed))


func _make_color_option(current: Color, entries: Array) -> OptionButton:
	var option := OptionButton.new()
	option.focus_mode = Control.FOCUS_ALL
	var best := 0
	var best_distance := 1.0e9
	for i in range(entries.size()):
		var c: Color = entries[i]["color"]
		var dr := c.r - current.r
		var dg := c.g - current.g
		var db := c.b - current.b
		var distance := dr * dr + dg * dg + db * db
		if distance < best_distance:
			best_distance = distance
			best = i
	for entry in entries:
		option.add_item(str(entry["name"]))
	option.selected = best
	return option


func _refresh_character_controls() -> void:
	_name_edit.text = _profile.display_name
	_accent_option.selected = _nearest_color_index(ACCENTS, _profile.accent_color)
	_lantern_option.selected = _nearest_color_index(LANTERNS, _profile.lantern_color)
	_fov_slider.value = _profile.fov
	_character_sensitivity_slider.value = _profile.sensitivity_multiplier
	_speed_slider.value = _profile.speed_multiplier


func _nearest_color_index(entries: Array, color: Color) -> int:
	var best := 0
	var best_distance := 1.0e9
	for i in range(entries.size()):
		var c: Color = entries[i]["color"]
		var dr := c.r - color.r
		var dg := c.g - color.g
		var db := c.b - color.b
		var distance := dr * dr + dg * dg + db * db
		if distance < best_distance:
			best_distance = distance
			best = i
	return best


func _on_character_pressed() -> void:
	_refresh_character_controls()
	_show_panel(_character_panel)
	_name_edit.call_deferred("grab_focus")


func _on_name_changed(text: String) -> void:
	_profile.display_name = text


func _on_accent_selected(index: int) -> void:
	_profile.accent_color = ACCENTS[index]["color"]


func _on_lantern_selected(index: int) -> void:
	_profile.lantern_color = LANTERNS[index]["color"]


func _on_fov_changed(value: float) -> void:
	_profile.fov = value


func _on_character_sensitivity_changed(value: float) -> void:
	_profile.sensitivity_multiplier = value


func _on_speed_changed(value: float) -> void:
	_profile.speed_multiplier = value


func _on_character_reset_pressed() -> void:
	_profile.reset_defaults()
	_profile.save()
	_refresh_character_controls()


# --- Options ---------------------------------------------------------------


func _build_options() -> void:
	var parts := _make_panel("OptionsPanel")
	_options_panel = parts[0]
	var box: VBoxContainer = parts[1]

	box.add_child(_make_title("Options", 26, ACCENT_COLOR))

	_sensitivity_slider = _make_slider(0.0005, 0.006, 0.0001, MenuSettings.mouse_sensitivity)
	_sensitivity_slider.value_changed.connect(_on_sensitivity_changed)
	box.add_child(_labeled("Mouse sensitivity", _sensitivity_slider))

	_invert_check = CheckButton.new()
	_invert_check.text = "Invert Y axis"
	_invert_check.button_pressed = MenuSettings.invert_y
	_invert_check.toggled.connect(_on_invert_changed)
	box.add_child(_invert_check)

	_volume_slider = _make_slider(0.0, 1.0, 0.01, MenuSettings.master_volume)
	_volume_slider.value_changed.connect(_on_volume_changed)
	box.add_child(_labeled("Master volume", _volume_slider))

	_music_slider = _make_slider(0.0, 1.0, 0.01, MenuSettings.music_volume)
	_music_slider.value_changed.connect(_on_music_changed)
	box.add_child(_labeled("Music volume", _music_slider))

	_sfx_slider = _make_slider(0.0, 1.0, 0.01, MenuSettings.sfx_volume)
	_sfx_slider.value_changed.connect(_on_sfx_changed)
	box.add_child(_labeled("SFX volume", _sfx_slider))

	_fullscreen_check = CheckButton.new()
	_fullscreen_check.text = "Fullscreen"
	_fullscreen_check.button_pressed = MenuSettings.fullscreen
	_fullscreen_check.toggled.connect(_on_fullscreen_changed)
	box.add_child(_fullscreen_check)

	_vsync_check = CheckButton.new()
	_vsync_check.text = "VSync"
	_vsync_check.button_pressed = MenuSettings.vsync
	_vsync_check.toggled.connect(_on_vsync_changed)
	box.add_child(_vsync_check)

	var language_row := HBoxContainer.new()
	var language_label := Label.new()
	language_label.text = "Language"
	language_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	language_row.add_child(language_label)
	_language_option = OptionButton.new()
	_language_option.focus_mode = Control.FOCUS_ALL
	_language_option.add_item("English")
	_language_option.add_item("Español")
	_language_option.selected = I18n.language
	_language_option.item_selected.connect(_on_language_selected)
	language_row.add_child(_language_option)
	box.add_child(language_row)

	box.add_spacer(true)
	box.add_child(_make_button("Reset Values", _on_reset_pressed))
	box.add_child(_make_button("Back", _on_back_pressed))


func _refresh_options_controls() -> void:
	_sensitivity_slider.value = MenuSettings.mouse_sensitivity
	_invert_check.button_pressed = MenuSettings.invert_y
	_volume_slider.value = MenuSettings.master_volume
	_music_slider.value = MenuSettings.music_volume
	_sfx_slider.value = MenuSettings.sfx_volume
	_fullscreen_check.button_pressed = MenuSettings.fullscreen
	_vsync_check.button_pressed = MenuSettings.vsync


func _on_options_pressed() -> void:
	_refresh_options_controls()
	_show_panel(_options_panel)
	_sensitivity_slider.call_deferred("grab_focus")


func _on_sensitivity_changed(value: float) -> void:
	MenuSettings.mouse_sensitivity = value


func _on_invert_changed(value: bool) -> void:
	MenuSettings.invert_y = value


func _on_volume_changed(value: float) -> void:
	MenuSettings.master_volume = value
	MenuSettings.apply_audio()


func _on_music_changed(value: float) -> void:
	MenuSettings.music_volume = value
	MenuSettings.apply_audio()


func _on_sfx_changed(value: float) -> void:
	MenuSettings.sfx_volume = value
	MenuSettings.apply_audio()


func _on_fullscreen_changed(value: bool) -> void:
	MenuSettings.fullscreen = value
	MenuSettings.apply_video()


func _on_vsync_changed(value: bool) -> void:
	MenuSettings.vsync = value
	MenuSettings.apply_video()


func _on_language_selected(index: int) -> void:
	I18n.set_language(index)


func _on_reset_pressed() -> void:
	MenuSettings.reset_defaults()
	_refresh_options_controls()
	_seed_edit.text = MenuSettings.world_seed
	_refresh_seed_info()


# --- Dev tools -------------------------------------------------------------


func _build_dev_panel() -> void:
	var parts := _make_panel("DevPanel")
	_dev_panel = parts[0]
	var box: VBoxContainer = parts[1]

	box.add_child(_make_title("Dev Tools", 26, ACCENT_COLOR))

	_godmode_check = CheckButton.new()
	_godmode_check.text = "Godmode (fly + noclip + infinite jetpack fuel)"
	_godmode_check.button_pressed = MenuSettings.godmode
	_godmode_check.toggled.connect(_on_godmode_changed)
	box.add_child(_godmode_check)

	_time_scale_slider = _make_slider(0.1, 3.0, 0.1, MenuSettings.time_scale)
	_time_scale_slider.value_changed.connect(_on_time_scale_changed)
	box.add_child(_labeled("Time scale (Engine.time_scale)", _time_scale_slider))

	_dev_info = _make_title("", 14, MUTED_COLOR)
	_dev_info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	box.add_child(_dev_info)

	box.add_child(_make_button("Open Construct (White Room)", _on_construct_pressed))
	box.add_child(_make_button("Reload Main Menu", _on_reload_menu_pressed))
	box.add_spacer(true)
	box.add_child(_make_button("Back", _on_back_pressed))


func _on_dev_pressed() -> void:
	_godmode_check.button_pressed = MenuSettings.godmode
	_time_scale_slider.value = MenuSettings.time_scale
	var scenes := SceneCatalog.list_scenes().size()
	var models := SceneCatalog.list_models().size()
	_dev_info.text = "Catalog: %d scenes · %d models\nSeed: %s · Island seed: %d" % [
		scenes, models, MenuSettings.world_seed, MenuSettings.island_seed_value()]
	_show_panel(_dev_panel)
	_godmode_check.call_deferred("grab_focus")


func _on_godmode_changed(value: bool) -> void:
	MenuSettings.godmode = value
	MenuSettings.save_settings()


func _on_time_scale_changed(value: float) -> void:
	MenuSettings.time_scale = value
	MenuSettings.apply_dev()


func _on_reload_menu_pressed() -> void:
	MenuSettings.save_settings()
	MenuSettings.apply_dev()
	get_tree().reload_current_scene()


# --- Shared actions --------------------------------------------------------


func _on_play_pressed() -> void:
	MenuSettings.save_settings()
	_profile.save()
	get_tree().paused = false
	Game.menu_open = false
	get_tree().change_scene_to_file("res://scenes/main.tscn")


func _on_construct_pressed() -> void:
	MenuSettings.save_settings()
	_profile.save()
	get_tree().paused = false
	Game.menu_open = false
	get_tree().change_scene_to_file("res://scenes/construct.tscn")


func _on_asset_library_pressed() -> void:
	MenuSettings.save_settings()
	_profile.save()
	get_tree().paused = false
	Game.menu_open = false
	get_tree().change_scene_to_file("res://scenes/asset_library.tscn")


func _on_quit_pressed() -> void:
	MenuSettings.save_settings()
	_profile.save()
	get_tree().quit(0)


func _on_back_pressed() -> void:
	MenuSettings.save_settings()
	_profile.save()
	_show_main()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel") and _any_panel_visible():
		_on_back_pressed()


func _make_title(text: String, size: int, color: Color) -> Label:
	var label := Label.new()
	label.text = text
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.add_theme_font_size_override("font_size", size)
	label.add_theme_color_override("font_color", color)
	label.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.8))
	label.add_theme_constant_override("shadow_offset_x", 2)
	label.add_theme_constant_override("shadow_offset_y", 2)
	return label


func _make_button(text: String, callback: Callable) -> Button:
	var button := Button.new()
	button.text = text
	button.custom_minimum_size = Vector2(240.0, 44.0)
	button.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	button.focus_mode = Control.FOCUS_ALL
	button.pressed.connect(callback)
	return button


func _make_slider(min_value: float, max_value: float, step: float, value: float) -> HSlider:
	var slider := HSlider.new()
	slider.min_value = min_value
	slider.max_value = max_value
	slider.step = step
	slider.value = value
	slider.custom_minimum_size = Vector2(220.0, 24.0)
	slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	slider.focus_mode = Control.FOCUS_ALL
	return slider


func _labeled(text: String, control: Control) -> VBoxContainer:
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 4)
	var label := Label.new()
	label.text = text
	label.add_theme_font_size_override("font_size", 15)
	label.add_theme_color_override("font_color", MUTED_COLOR)
	box.add_child(label)
	box.add_child(control)
	return box
