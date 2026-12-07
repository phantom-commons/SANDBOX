extends CanvasLayer

## Pause menu, instanced in scenes/main.tscn. Pattern adapted from
## COGITO's pause_menu_controller.gd (Godot/Play/new folder/COGITO/EasyMenus):
## toggle with ui_cancel, resume button takes focus, options is a shared
## sub-panel. Two rules from the Godot pause trap:
##  1. This layer must run while paused (PROCESS_MODE_ALWAYS, also set
##     in pause_menu.tscn) or the menu freezes with the game.
##  2. Always clear get_tree().paused before changing scenes.
## Game.menu_open is the flag the Sandbox player already uses to block
## input while a menu is open (see hud.gd F1 handling).

const TEXT_COLOR := Color(0.90, 0.94, 1.0, 1.0)
const MUTED_COLOR := Color(0.70, 0.78, 0.90, 0.9)
const ACCENT_COLOR := Color(0.45, 0.80, 0.65, 1.0)

var _dim: ColorRect
var _panel: PanelContainer
var _options_panel: PanelContainer
var _resume_button: Button
var _sensitivity_slider: HSlider
var _invert_check: CheckButton
var _volume_slider: HSlider
var _music_slider: HSlider
var _sfx_slider: HSlider
var _fullscreen_check: CheckButton
var _vsync_check: CheckButton
var _godmode_check: CheckButton
var _info_label: Label


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	layer = 10
	_build_ui()
	_panel.hide()
	_options_panel.hide()


func is_open() -> bool:
	return _panel.visible


func open_pause_menu() -> void:
	MenuSettings.load_settings()
	_refresh_controls()
	_info_label.text = "Seed: %s · Godmode: %s" % [
		MenuSettings.world_seed, "ON" if MenuSettings.godmode else "off"]
	_options_panel.hide()
	_panel.show()
	get_tree().paused = true
	Game.menu_open = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_resume_button.call_deferred("grab_focus")


func close_pause_menu() -> void:
	MenuSettings.save_settings()
	_panel.hide()
	_options_panel.hide()
	get_tree().paused = false
	Game.menu_open = false
	if get_tree().get_first_node_in_group("player") != null:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _input(event: InputEvent) -> void:
	if not event.is_action_pressed("ui_cancel"):
		return
	if _options_panel.visible:
		_close_options()
		get_viewport().set_input_as_handled()
	elif _panel.visible:
		close_pause_menu()
		get_viewport().set_input_as_handled()
	else:
		open_pause_menu()
		get_viewport().set_input_as_handled()


func _build_ui() -> void:
	var dim := ColorRect.new()
	dim.name = "Dim"
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	dim.color = Color(0.01, 0.02, 0.03, 0.62)
	dim.mouse_filter = Control.MOUSE_FILTER_STOP
	# The dim must hide with the panel, so it lives inside _panel's tree
	# logic below: panel visibility is driven by _panel, dim by _dim var.
	_dim = dim
	add_child(dim)

	_panel = _make_center_panel("PausePanel")
	var box := _panel_box(_panel)
	box.add_child(_make_title("Paused", 30, ACCENT_COLOR))
	_info_label = _make_title("", 14, MUTED_COLOR)
	box.add_child(_info_label)
	box.add_spacer(true)
	_resume_button = _make_button("Resume", _on_resume_pressed)
	box.add_child(_resume_button)
	box.add_child(_make_button("Restart Level", _on_restart_pressed))
	box.add_child(_make_button("Options", _on_options_pressed))
	box.add_child(_make_button("Open Construct (White Room)", _on_construct_pressed))
	box.add_child(_make_button("Quit to Main Menu", _on_quit_to_menu_pressed))
	box.add_child(_make_button("Quit Game", _on_quit_game_pressed))
	box.add_spacer(true)
	box.add_child(_make_title("Esc resume · F1 language in main Options", 13, MUTED_COLOR))

	_options_panel = _make_center_panel("OptionsPanel")
	var options_box := _panel_box(_options_panel)
	options_box.add_child(_make_title("Options", 26, ACCENT_COLOR))

	_sensitivity_slider = _make_slider(0.0005, 0.006, 0.0001, MenuSettings.mouse_sensitivity)
	_sensitivity_slider.value_changed.connect(_on_sensitivity_changed)
	options_box.add_child(_labeled("Mouse sensitivity", _sensitivity_slider))

	_invert_check = CheckButton.new()
	_invert_check.text = "Invert Y axis"
	_invert_check.toggled.connect(_on_invert_toggled)
	options_box.add_child(_invert_check)

	_volume_slider = _make_slider(0.0, 1.0, 0.01, MenuSettings.master_volume)
	_volume_slider.value_changed.connect(_on_volume_changed)
	options_box.add_child(_labeled("Master volume", _volume_slider))

	_music_slider = _make_slider(0.0, 1.0, 0.01, MenuSettings.music_volume)
	_music_slider.value_changed.connect(_on_music_changed)
	options_box.add_child(_labeled("Music volume", _music_slider))

	_sfx_slider = _make_slider(0.0, 1.0, 0.01, MenuSettings.sfx_volume)
	_sfx_slider.value_changed.connect(_on_sfx_changed)
	options_box.add_child(_labeled("SFX volume", _sfx_slider))

	_fullscreen_check = CheckButton.new()
	_fullscreen_check.text = "Fullscreen"
	_fullscreen_check.toggled.connect(_on_fullscreen_toggled)
	options_box.add_child(_fullscreen_check)

	_vsync_check = CheckButton.new()
	_vsync_check.text = "VSync"
	_vsync_check.toggled.connect(_on_vsync_toggled)
	options_box.add_child(_vsync_check)

	_godmode_check = CheckButton.new()
	_godmode_check.text = "Godmode (fly + noclip)"
	_godmode_check.toggled.connect(_on_godmode_toggled)
	options_box.add_child(_godmode_check)

	options_box.add_spacer(true)
	options_box.add_child(_make_button("Back", _on_back_pressed))
	_sync_visibility()


func _sync_visibility() -> void:
	var show_dim := (_panel != null and _panel.visible) or (_options_panel != null and _options_panel.visible)
	if _dim != null:
		_dim.visible = show_dim


func _make_center_panel(panel_name: String) -> PanelContainer:
	var panel := PanelContainer.new()
	panel.name = panel_name
	panel.set_anchors_preset(Control.PRESET_CENTER)
	panel.offset_left = -260.0
	panel.offset_top = -310.0
	panel.offset_right = 260.0
	panel.offset_bottom = 310.0
	panel.visibility_changed.connect(_sync_visibility)
	add_child(panel)
	return panel


func _panel_box(panel: PanelContainer) -> VBoxContainer:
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
	return box


func _refresh_controls() -> void:
	_sensitivity_slider.value = MenuSettings.mouse_sensitivity
	_invert_check.button_pressed = MenuSettings.invert_y
	_volume_slider.value = MenuSettings.master_volume
	_music_slider.value = MenuSettings.music_volume
	_sfx_slider.value = MenuSettings.sfx_volume
	_fullscreen_check.button_pressed = MenuSettings.fullscreen
	_vsync_check.button_pressed = MenuSettings.vsync
	_godmode_check.button_pressed = MenuSettings.godmode


func _on_resume_pressed() -> void:
	close_pause_menu()


func _on_restart_pressed() -> void:
	MenuSettings.save_settings()
	get_tree().paused = false
	Game.menu_open = false
	get_tree().reload_current_scene()


func _on_options_pressed() -> void:
	_panel.hide()
	_options_panel.show()
	_sensitivity_slider.call_deferred("grab_focus")


func _on_back_pressed() -> void:
	_close_options()


func _close_options() -> void:
	MenuSettings.save_settings()
	_options_panel.hide()
	_panel.show()
	_resume_button.call_deferred("grab_focus")


func _on_construct_pressed() -> void:
	MenuSettings.save_settings()
	get_tree().paused = false
	Game.menu_open = false
	get_tree().change_scene_to_file("res://scenes/construct.tscn")


func _on_quit_to_menu_pressed() -> void:
	MenuSettings.save_settings()
	get_tree().paused = false
	Game.menu_open = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	get_tree().change_scene_to_file("res://scenes/main_menu.tscn")


func _on_quit_game_pressed() -> void:
	MenuSettings.save_settings()
	get_tree().paused = false
	Game.menu_open = false
	get_tree().quit(0)


func _on_sensitivity_changed(value: float) -> void:
	MenuSettings.mouse_sensitivity = value


func _on_invert_toggled(enabled: bool) -> void:
	MenuSettings.invert_y = enabled


func _on_volume_changed(value: float) -> void:
	MenuSettings.master_volume = value
	MenuSettings.apply_audio()


func _on_music_changed(value: float) -> void:
	MenuSettings.music_volume = value
	MenuSettings.apply_audio()


func _on_sfx_changed(value: float) -> void:
	MenuSettings.sfx_volume = value
	MenuSettings.apply_audio()


func _on_fullscreen_toggled(enabled: bool) -> void:
	MenuSettings.fullscreen = enabled
	MenuSettings.apply_video()


func _on_vsync_toggled(enabled: bool) -> void:
	MenuSettings.vsync = enabled
	MenuSettings.apply_video()


func _on_godmode_toggled(enabled: bool) -> void:
	MenuSettings.godmode = enabled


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
