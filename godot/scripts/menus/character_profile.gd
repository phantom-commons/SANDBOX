class_name CharacterProfile
extends RefCounted

## Character/presentation profile edited from the Character menu.
## Adapted from Umbral's profile.gd (Godot/Umbral/client/scripts/profile.gd):
## local only, stored as JSON, never synced anywhere. The FPS player
## multiplies MenuSettings.mouse_sensitivity by sensitivity_multiplier,
## adopts fov as its base FOV, tints the lantern light with lantern_color,
## and scales walk/sprint speed by speed_multiplier.

const PATH := "user://character.json"
const FILE_VERSION := 1
const FOV_MIN := 60.0
const FOV_MAX := 100.0
const SENSITIVITY_MIN := 0.3
const SENSITIVITY_MAX := 2.5
const SPEED_MIN := 0.5
const SPEED_MAX := 2.0
const DEFAULT_FOV := 75.0
const DEFAULT_SENSITIVITY := 1.0
const DEFAULT_SPEED := 1.0

var display_name := "Wanderer"
var accent_color := Color(0.45, 0.80, 0.65)
var lantern_color := Color(1.0, 0.88, 0.65)
var fov := DEFAULT_FOV
var sensitivity_multiplier := DEFAULT_SENSITIVITY
var speed_multiplier := DEFAULT_SPEED
var minimal_hud := false


## Tests point this at a throwaway file via SANDBOX_CHARACTER_PATH so a
## smoke run never touches the real profile.
static func path() -> String:
	var override := OS.get_environment("SANDBOX_CHARACTER_PATH")
	return override if not override.is_empty() else PATH


static func load_or_create() -> CharacterProfile:
	var profile := CharacterProfile.new()
	var file_path := path()
	if not FileAccess.file_exists(file_path):
		return profile
	var text := FileAccess.get_file_as_string(file_path)
	if text.is_empty():
		return profile
	var parsed: Variant = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		return profile
	var data: Dictionary = parsed
	if int(data.get("version", 0)) != FILE_VERSION:
		return profile

	profile.display_name = str(data.get("display_name", profile.display_name))
	profile.fov = clampf(float(data.get("fov", DEFAULT_FOV)), FOV_MIN, FOV_MAX)
	profile.sensitivity_multiplier = clampf(
		float(data.get("sensitivity_multiplier", DEFAULT_SENSITIVITY)),
		SENSITIVITY_MIN, SENSITIVITY_MAX)
	profile.speed_multiplier = clampf(
		float(data.get("speed_multiplier", DEFAULT_SPEED)), SPEED_MIN, SPEED_MAX)
	profile.accent_color = _parse_color(str(data.get("accent_color", "")), profile.accent_color)
	profile.lantern_color = _parse_color(str(data.get("lantern_color", "")), profile.lantern_color)
	profile.minimal_hud = bool(data.get("minimal_hud", false))
	return profile


static func _parse_color(value: String, fallback: Color) -> Color:
	if value.is_empty():
		return fallback
	var parsed := Color.from_string(value, Color(-1.0, -1.0, -1.0))
	if parsed.r < 0.0:
		return fallback
	return parsed


func save() -> void:
	var file_path := path()
	var file := FileAccess.open(file_path, FileAccess.WRITE)
	if file == null:
		push_warning("CharacterProfile: cannot write %s (error %d)" % [file_path, FileAccess.get_open_error()])
		return
	file.store_string(JSON.stringify({
		"version": FILE_VERSION,
		"display_name": display_name,
		"fov": fov,
		"sensitivity_multiplier": sensitivity_multiplier,
		"speed_multiplier": speed_multiplier,
		"accent_color": "#" + accent_color.to_html(false),
		"lantern_color": "#" + lantern_color.to_html(false),
		"minimal_hud": minimal_hud,
	}, "\t"))
	file.close()


func reset_defaults() -> void:
	display_name = "Wanderer"
	accent_color = Color(0.45, 0.80, 0.65)
	lantern_color = Color(1.0, 0.88, 0.65)
	fov = DEFAULT_FOV
	sensitivity_multiplier = DEFAULT_SENSITIVITY
	speed_multiplier = DEFAULT_SPEED
	minimal_hud = false
