extends CanvasLayer
## HUD: objective, altitude/velocity/gravity readout, hotbar with carry weight,
## interaction prompts, and the F1 Options menu. English is the default language.

var objective_label: Label
var status_label: Label
var controls_label: Label
var stats_label: Label
var weight_label: Label
var prompt_label: Label
var message_label: Label
var hotbar: HBoxContainer
var slot_panels: Array[Panel] = []
var slot_labels: Array[Label] = []
var apartment_found: bool = false
var settings_panel: PanelContainer
var option_button: OptionButton
var title_label: Label
var language_label: Label
var close_button: Button
var player: Node
var slot_style := StyleBoxFlat.new()
var selected_style := StyleBoxFlat.new()


func _ready() -> void:
	var panel := ColorRect.new()
	panel.color = Color(0, 0, 0, 0.45)
	panel.position = Vector2(16, 16)
	panel.size = Vector2(760, 100)
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(panel)

	objective_label = _label("", Vector2(28, 22), Vector2(740, 26), 17)
	status_label = _label("", Vector2(28, 50), Vector2(740, 24), 14)
	controls_label = _label("", Vector2(28, 76), Vector2(740, 40), 12)
	controls_label.autowrap_mode = TextServer.AUTOWRAP_WORD
	stats_label = _label("", Vector2(900, 20), Vector2(360, 80), 15)
	stats_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_label("+", Vector2(624, 336), Vector2(32, 32), 28).horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	prompt_label = _label("", Vector2(340, 380), Vector2(600, 28), 18)
	prompt_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	message_label = _label("", Vector2(340, 520), Vector2(600, 28), 18)
	message_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	message_label.add_theme_color_override("font_color", Color(1.0, 0.85, 0.5))
	weight_label = _label("", Vector2(340, 594), Vector2(600, 24), 14)
	weight_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_build_hotbar()
	_build_settings_menu()
	I18n.language_changed.connect(_on_language_changed)
	_on_language_changed(I18n.language)


func _build_hotbar() -> void:
	slot_style.bg_color = Color(0, 0, 0, 0.5)
	slot_style.set_border_width_all(2)
	slot_style.border_color = Color(1, 1, 1, 0.25)
	selected_style.bg_color = Color(0.15, 0.12, 0.05, 0.7)
	selected_style.set_border_width_all(3)
	selected_style.border_color = Color(1.0, 0.8, 0.35)
	hotbar = HBoxContainer.new()
	hotbar.add_theme_constant_override("separation", 6)
	hotbar.position = Vector2(640 - (Inventory.SLOT_COUNT * 86 - 6) * 0.5, 622)
	hotbar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(hotbar)
	for i in Inventory.SLOT_COUNT:
		var p := Panel.new()
		p.custom_minimum_size = Vector2(80, 80)
		p.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var key := Label.new()
		key.text = str(i + 1)
		key.position = Vector2(6, 2)
		key.add_theme_font_size_override("font_size", 12)
		key.add_theme_color_override("font_color", Color(1, 1, 1, 0.6))
		p.add_child(key)
		var l := Label.new()
		l.position = Vector2(2, 22)
		l.size = Vector2(76, 56)
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		l.autowrap_mode = TextServer.AUTOWRAP_WORD
		l.add_theme_font_size_override("font_size", 13)
		p.add_child(l)
		hotbar.add_child(p)
		slot_panels.append(p)
		slot_labels.append(l)


func _build_settings_menu() -> void:
	settings_panel = PanelContainer.new()
	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 12)
	title_label = Label.new()
	title_label.add_theme_font_size_override("font_size", 22)
	vbox.add_child(title_label)
	language_label = Label.new()
	language_label.add_theme_font_size_override("font_size", 16)
	vbox.add_child(language_label)
	option_button = OptionButton.new()
	option_button.add_item("English")
	option_button.add_item("Español")
	option_button.item_selected.connect(_on_language_selected)
	vbox.add_child(option_button)
	close_button = Button.new()
	close_button.pressed.connect(_close_settings)
	vbox.add_child(close_button)
	settings_panel.add_child(vbox)
	settings_panel.position = Vector2(450, 250)
	settings_panel.visible = false
	add_child(settings_panel)


func _label(text: String, position: Vector2, size: Vector2, font_size: int) -> Label:
	var label := Label.new()
	label.text = text
	label.position = position
	label.size = size
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", Color(0.93, 0.95, 0.99))
	label.add_theme_color_override("font_outline_color", Color(0, 0, 0))
	label.add_theme_constant_override("outline_size", 5)
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(label)
	return label


func set_apartment_status(found: bool) -> void:
	apartment_found = found
	status_label.text = I18n.t("apartment_found" if found else "apartment_missing")


func _process(_delta: float) -> void:
	if player == null or not is_instance_valid(player):
		player = get_tree().get_first_node_in_group("player")
		if player == null:
			return
		player.inventory.changed.connect(_refresh_hotbar)
		_refresh_hotbar()
	var alt: float = player.altitude()
	var v: Vector3 = player.velocity
	var zone := "zone_land"
	if player.underwater:
		zone = "zone_under"
	elif player.swimming:
		zone = "zone_sea"
	elif Game.space_factor(alt) >= 0.99:
		zone = "zone_space"
	elif alt > Game.SPACE_ALTITUDE * 0.3:
		zone = "zone_high"
	var hours := int(Game.time_of_day)
	var minutes := int((Game.time_of_day - hours) * 60.0)
	var text := I18n.t("hud_stats") % [alt, v.length(), v.y, Game.gravity_at(alt), int(Game.air_density_at(alt) * 100.0), I18n.t(zone)]
	text += "\n" + I18n.t("hud_time") % [hours, minutes]
	if player.inventory.has("jetpack"):
		text += "   " + I18n.t("hud_fuel") % int(100.0 * player.fuel / player.JETPACK_FUEL_MAX)
	stats_label.text = text
	weight_label.text = I18n.t("hud_weight") % [player.inventory.total_weight(), Inventory.MAX_WEIGHT, player.load_factor()]
	prompt_label.text = player.focus_text
	message_label.text = player.message if player.message_time > 0.0 else ""


func _refresh_hotbar() -> void:
	var inv: Inventory = player.inventory
	for i in Inventory.SLOT_COUNT:
		var slot: Dictionary = inv.slots[i]
		var id: String = slot.get("id", "")
		slot_labels[i].text = "" if id == "" else "%s\nx%d" % [ItemDB.display_name(id), int(slot.get("count", 0))]
		slot_panels[i].add_theme_stylebox_override("panel", selected_style if i == inv.selected else slot_style)


func _on_language_selected(index: int) -> void:
	I18n.set_language(index)


func _on_language_changed(_language: int) -> void:
	objective_label.text = I18n.t("objective")
	controls_label.text = I18n.t("controls")
	status_label.text = I18n.t("apartment_found" if apartment_found else "apartment_missing")
	title_label.text = I18n.t("settings")
	language_label.text = I18n.t("language")
	close_button.text = I18n.t("close")
	option_button.set_item_text(0, I18n.t("english"))
	option_button.set_item_text(1, I18n.t("spanish"))
	option_button.select(I18n.language)
	if player and is_instance_valid(player):
		_refresh_hotbar()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_F1:
		if settings_panel.visible:
			_close_settings()
		else:
			settings_panel.visible = true
			Game.menu_open = true
			Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		get_viewport().set_input_as_handled()


func _close_settings() -> void:
	settings_panel.visible = false
	Game.menu_open = false
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
