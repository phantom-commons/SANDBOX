extends Node
## Autoload: world constants, the altitude model and the day clock shared by every system.

const SEA_LEVEL := 0.0
const G0 := 9.8
## Scaled-down planet so space is reachable with a jetpack.
const PLANET_RADIUS := 800.0
const AIR_SCALE_HEIGHT := 450.0
const SPACE_ALTITUDE := 1500.0
const WATER_DENSITY := 1000.0
const DAY_LENGTH_SECONDS := 720.0

var menu_open := false
var time_of_day := 9.0
var time_scale := 1.0


func _ready() -> void:
	_register_inputs()


func _process(delta: float) -> void:
	time_of_day = fmod(time_of_day + delta * time_scale * 24.0 / DAY_LENGTH_SECONDS, 24.0)


## Inverse-square gravity in m/s^2.
func gravity_at(altitude: float) -> float:
	var r := PLANET_RADIUS / (PLANET_RADIUS + maxf(altitude - SEA_LEVEL, 0.0))
	return G0 * r * r


## Relative air density: 1.0 at sea level, falling exponentially with altitude.
func air_density_at(altitude: float) -> float:
	return exp(-maxf(altitude - SEA_LEVEL, 0.0) / AIR_SCALE_HEIGHT)


## 0 in the lower atmosphere, 1 in space.
func space_factor(altitude: float) -> float:
	return smoothstep(SPACE_ALTITUDE * 0.3, SPACE_ALTITUDE, altitude)


## 0 at night, 1 at full day.
func daylight() -> float:
	return smoothstep(-0.08, 0.25, sin(sun_angle()))


## Sun angle above the eastern horizon in radians: 0 at 06:00, PI/2 at noon.
func sun_angle() -> float:
	return (time_of_day - 6.0) / 24.0 * TAU


func _register_inputs() -> void:
	var keys := {
		"interact": KEY_E,
		"drop": KEY_G,
		"swim_down": KEY_CTRL,
		"slot_1": KEY_1, "slot_2": KEY_2, "slot_3": KEY_3,
		"slot_4": KEY_4, "slot_5": KEY_5, "slot_6": KEY_6,
	}
	for action in keys:
		if InputMap.has_action(action):
			continue
		InputMap.add_action(action)
		var ev := InputEventKey.new()
		ev.physical_keycode = keys[action]
		InputMap.action_add_event(action, ev)
	var buttons := {"use": MOUSE_BUTTON_LEFT, "grab": MOUSE_BUTTON_RIGHT}
	for action in buttons:
		if InputMap.has_action(action):
			continue
		InputMap.add_action(action)
		var mb := InputEventMouseButton.new()
		mb.button_index = buttons[action]
		InputMap.action_add_event(action, mb)
