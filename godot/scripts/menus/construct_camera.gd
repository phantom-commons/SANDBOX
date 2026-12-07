class_name ConstructCamera
extends Node3D

## Mobile/dev camera for the Construct: two tactile joysticks.
## Left stick orbits the displayed object; right stick moves the camera
## position and zooms. The camera locks to the model that is pulled in.

const MIN_DISTANCE := 0.5
const MAX_DISTANCE := 80.0
const ORBIT_SPEED := 1.7
const POSITION_SPEED := 2.2
const ZOOM_SPEED := 2.5
const PITCH_MIN := 0.0
const PITCH_MAX := 1.35

var camera: Camera3D
var target: Node3D = null

var _target_center := Vector3.ZERO
var _target_size := Vector3.ZERO

var yaw := -0.5
var pitch := 0.35
var distance := 4.0
var target_yaw := -0.5
var target_pitch := 0.35
var target_distance := 4.0
var offset := Vector3.ZERO
var target_offset := Vector3.ZERO

var _ui: CanvasLayer
var _left_base: Control
var _right_base: Control
var _left_knob: Control
var _right_knob: Control
var _left_stick := Vector2.ZERO
var _right_stick := Vector2.ZERO
var _last_left_position := Vector2.ZERO
var _last_right_position := Vector2.ZERO
var _left_active := false
var _right_active := false
var _left_index := -1
var _right_index := -1


func _ready() -> void:
	camera = Camera3D.new()
	camera.name = "Camera"
	camera.fov = 50.0
	add_child(camera)
	camera.make_current()
	_build_joysticks()
	if target == null:
		frame_clear()


func _process(delta: float) -> void:
	_apply_input(delta)
	var smooth := 1.0 - exp(-14.0 * delta)
	yaw = lerp_angle(yaw, target_yaw, smooth)
	pitch = lerpf(pitch, target_pitch, smooth)
	distance = lerpf(distance, target_distance, smooth)
	offset = offset.lerp(target_offset, smooth)

	var spherical := Vector3(cos(pitch) * sin(yaw), sin(pitch), cos(pitch) * cos(yaw))
	var pos := _target_center + spherical * distance + offset
	pos.y = maxf(pos.y, 0.2)
	camera.global_position = pos
	camera.look_at(_target_center, Vector3.UP)
	_update_knobs()


func _apply_input(delta: float) -> void:
	if _left_active:
		_left_stick = _stick_from_point(_last_left_position, _left_base)
	else:
		_left_stick = Vector2.ZERO
	if _right_active:
		_right_stick = _stick_from_point(_last_right_position, _right_base)
	else:
		_right_stick = Vector2.ZERO

	if _left_active:
		target_yaw = lerp_angle(target_yaw, target_yaw - _left_stick.x * ORBIT_SPEED * delta, 1.0)
		target_pitch = clampf(
			target_pitch - _left_stick.y * ORBIT_SPEED * 0.65 * delta,
			PITCH_MIN,
			PITCH_MAX
		)
	if _right_active:
		target_offset.x = clampf(
			target_offset.x + _right_stick.x * POSITION_SPEED * delta,
			-10.0,
			10.0
		)
		target_distance = clampf(
			target_distance - _right_stick.y * ZOOM_SPEED * delta,
			MIN_DISTANCE,
			MAX_DISTANCE
		)

	# Desktop keyboard: WASD moves the camera position (A/D) and zooms (W/S).
	# Arrow keys orbit the angle, as an alternative to the left stick.
	var move := Input.get_vector("left", "right", "backward", "forward")
	if move != Vector2.ZERO:
		target_offset.x = clampf(target_offset.x + move.x * POSITION_SPEED * delta, -10.0, 10.0)
		target_distance = clampf(target_distance - move.y * ZOOM_SPEED * delta, MIN_DISTANCE, MAX_DISTANCE)

	var orbit := Input.get_vector("ui_left", "ui_right", "ui_up", "ui_down")
	if orbit != Vector2.ZERO:
		target_yaw = lerp_angle(target_yaw, target_yaw - orbit.x * ORBIT_SPEED * delta, 1.0)
		target_pitch = clampf(
			target_pitch - orbit.y * ORBIT_SPEED * 0.65 * delta,
			PITCH_MIN,
			PITCH_MAX
		)


func _input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		if event.pressed:
			if _left_base.get_global_rect().has_point(event.position) and not _left_active:
				_left_active = true
				_left_index = event.index
				_last_left_position = event.position
			elif _right_base.get_global_rect().has_point(event.position) and not _right_active:
				_right_active = true
				_right_index = event.index
				_last_right_position = event.position
		else:
			if event.index == _left_index:
				_left_active = false
				_left_index = -1
				_left_stick = Vector2.ZERO
			elif event.index == _right_index:
				_right_active = false
				_right_index = -1
				_right_stick = Vector2.ZERO
	elif event is InputEventScreenDrag:
		if event.index == _left_index:
			_last_left_position = event.position
		elif event.index == _right_index:
			_last_right_position = event.position
	elif event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_LEFT:
			if event.pressed:
				if _left_base.get_global_rect().has_point(event.position) and not _left_active:
					_left_active = true
					_left_index = -2
					_last_left_position = event.position
				elif _right_base.get_global_rect().has_point(event.position) and not _right_active:
					_right_active = true
					_right_index = -3
					_last_right_position = event.position
			else:
				_left_active = false
				_right_active = false
				_left_index = -1
				_right_index = -1
	elif event is InputEventMouseMotion:
		if _left_active:
			_last_left_position = event.position
		elif _right_active:
			_last_right_position = event.position


func _stick_from_point(point: Vector2, base: Control) -> Vector2:
	var rect := base.get_global_rect()
	var center := rect.position + rect.size * 0.5
	var radius := rect.size.x * 0.5 - 4.0
	if radius <= 0.1:
		return Vector2.ZERO
	return (point - center).limit_length(radius) / radius


func _build_joysticks() -> void:
	_ui = CanvasLayer.new()
	_ui.layer = 20
	add_child(_ui)

	_left_base = _make_joystick(0.0, 24.0, Vector2(150.0, 150.0))
	_right_base = _make_joystick(1.0, -174.0, Vector2(150.0, 150.0))
	# The bases are Panels, not Controls added automatically: attach them to
	# the layer or they exist in memory but are never drawn.
	_ui.add_child(_left_base)
	_ui.add_child(_right_base)

	var hint_bg := Panel.new()
	hint_bg.name = "ControlHint"
	hint_bg.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	hint_bg.offset_left = -380.0
	hint_bg.offset_top = -52.0
	hint_bg.offset_right = 380.0
	hint_bg.offset_bottom = -18.0
	hint_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var hint_style := StyleBoxFlat.new()
	hint_style.bg_color = Color(0.03, 0.04, 0.05, 0.48)
	hint_style.set_corner_radius_all(12)
	hint_bg.add_theme_stylebox_override("panel", hint_style)
	_ui.add_child(hint_bg)

	var hint := Label.new()
	hint.set_anchors_preset(Control.PRESET_FULL_RECT)
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hint.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	hint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hint.text = "LEFT = ORBIT  ·  RIGHT = POSITION/ZOOM  ·  WASD = POSITION/ZOOM"
	hint.add_theme_font_size_override("font_size", 13)
	hint.add_theme_color_override("font_color", Color(1, 1, 1, 0.92))
	hint_bg.add_child(hint)


func _make_joystick(anchor_left: float, offset_left: float, size: Vector2) -> Panel:
	var base := Panel.new()
	base.name = "StickBase"
	base.mouse_filter = Control.MOUSE_FILTER_IGNORE
	base.anchor_left = anchor_left
	base.anchor_top = 1.0
	base.anchor_right = anchor_left
	base.anchor_bottom = 1.0
	base.offset_left = offset_left
	base.offset_top = -176.0
	base.offset_right = offset_left + size.x
	base.offset_bottom = -36.0

	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.03, 0.04, 0.05, 0.28)
	style.border_color = Color(1, 1, 1, 0.42)
	style.set_border_width_all(3)
	style.set_corner_radius_all(999)
	base.add_theme_stylebox_override("panel", style)

	var knob := Panel.new()
	knob.name = "Knob"
	knob.mouse_filter = Control.MOUSE_FILTER_IGNORE
	knob.custom_minimum_size = Vector2(64, 64)
	knob.offset_right = 64
	knob.offset_bottom = 64
	var knob_style := StyleBoxFlat.new()
	knob_style.bg_color = Color(1, 1, 1, 0.78)
	knob_style.set_corner_radius_all(999)
	knob.add_theme_stylebox_override("panel", knob_style)
	base.add_child(knob)

	var label := Label.new()
	label.text = "ORBIT" if anchor_left == 0.0 else "VIEW"
	label.set_anchors_preset(Control.PRESET_FULL_RECT)
	label.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.add_theme_font_size_override("font_size", 11)
	label.add_theme_color_override("font_color", Color(1, 1, 1, 0.45))
	base.add_child(label)

	if anchor_left == 0.0:
		_left_base = base
		_left_knob = knob
	else:
		_right_base = base
		_right_knob = knob

	return base


func _update_knobs() -> void:
	_move_knob(_left_knob, _left_base, _left_stick)
	_move_knob(_right_knob, _right_base, _right_stick)


func _move_knob(knob: Control, base: Control, stick: Vector2) -> void:
	if knob == null or base == null:
		return
	var radius := minf(base.size.x, base.size.y) * 0.5 - knob.size.x * 0.5 - 4.0
	if radius <= 0.1:
		return
	knob.position = base.size * 0.5 + stick * radius - knob.size * 0.5


func frame_model(instance: Node3D) -> void:
	target = instance
	_refresh_target_bounds()
	target_yaw = -0.5
	target_pitch = 0.35
	target_offset = Vector3.ZERO
	var largest := maxf(_target_size.x, maxf(_target_size.y, _target_size.z))
	target_distance = clampf(largest * 2.2, MIN_DISTANCE, MAX_DISTANCE)
	yaw = target_yaw
	pitch = target_pitch
	distance = target_distance
	offset = Vector3.ZERO


func frame_clear() -> void:
	target = null
	_target_center = Vector3.ZERO
	_target_size = Vector3.ZERO
	target_yaw = -0.5
	target_pitch = 0.35
	target_offset = Vector3.ZERO
	target_distance = 6.0
	yaw = target_yaw
	pitch = target_pitch
	distance = target_distance
	offset = Vector3.ZERO


func _refresh_target_bounds() -> void:
	if target != null and is_instance_valid(target):
		var local := ModelGallery.bounds_of(target)
		if local.size.length() > 0.001:
				var xf := target.global_transform
				var basis := xf.basis
				_target_center = xf * local.get_center()
				_target_size = local.size * Vector3(basis.x.length(), basis.y.length(), basis.z.length())
				return
	_target_center = target.global_position if target != null and is_instance_valid(target) else Vector3.ZERO
	_target_size = Vector3.ZERO