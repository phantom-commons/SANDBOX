extends CharacterBody3D
## First-person controller: momentum, carry weight, swimming, jetpack, head bob,
## inventory, light sources and grabbing physics props.

const WALK_SPEED := 4.2
const SPRINT_SPEED := 7.2
const GROUND_ACCEL := 16.0
const AIR_ACCEL := 3.0
const JUMP_VELOCITY := 4.6
const BODY_MASS := 75.0
## Lungs full of air: the body floats with ~80% submerged when carrying nothing.
const BODY_BUOYANCY := 1.25
const BODY_HEIGHT := 1.8
const SWIM_SPEED := 3.0
const JETPACK_THRUST := 24.0
const JETPACK_FUEL_MAX := 45.0
## Quadratic drag coefficient at sea level: terminal fall speed ~55 m/s.
const AIR_DRAG := 0.0032
const MOUSE_SENSITIVITY := 0.0022
const GRAB_MAX_MASS := 40.0
const THROW_IMPULSE := 40.0
const PUSH_FORCE := 80.0
const BASE_FOV := 75.0
const BOB_HEIGHT := 0.045
const BOB_SWAY := 0.03
const BOB_ROLL := 0.012

@onready var camera: Camera3D = $Camera3D
@onready var collision_shape: CollisionShape3D = $CollisionShape3D
@onready var flashlight: SpotLight3D = $Camera3D/Flashlight
@onready var ray: RayCast3D = $Camera3D/Interact
@onready var hand: Node3D = $Camera3D/Hand

var inventory := Inventory.new()
var profile: CharacterProfile
var base_fov := BASE_FOV
var pitch := 0.0
var base_camera_y := 1.62
var bob_phase := 0.0
var bob_amount := 0.0
var tilt := 0.0
var land_offset := 0.0
var land_velocity := 0.0
var swim_time := 0.0
var prev_vertical_speed := 0.0
var fuel := JETPACK_FUEL_MAX
var jet_locked := false
var jetpack_active := false
var swimming := false
var underwater := false
var lantern_on := true
var grabbed: RigidBody3D = null
var grab_distance := 2.0
var focus_text := ""
var message := ""
var message_time := 0.0
var held_light: FlickerLight
var _input_dir := Vector2.ZERO


func _ready() -> void:
	MenuSettings.load_settings()
	profile = CharacterProfile.load_or_create()
	base_fov = profile.fov
	add_to_group("player")
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	flashlight.visible = false
	flashlight.light_color = profile.lantern_color
	base_camera_y = camera.position.y
	ray.add_exception(self)
	held_light = FlickerLight.new()
	held_light.shadow_enabled = false
	held_light.position = Vector3(0, 0.25, 0)
	hand.add_child(held_light)
	inventory.changed.connect(_refresh_hand)
	_refresh_hand()


func menu_is_open() -> bool:
	return Game.menu_open or Input.mouse_mode != Input.MOUSE_MODE_CAPTURED


func _mouse_sensitivity() -> float:
	var mult := profile.sensitivity_multiplier if profile != null else 1.0
	return MenuSettings.mouse_sensitivity * mult


func _speed_multiplier() -> float:
	return profile.speed_multiplier if profile != null else 1.0


func say(text: String) -> void:
	message = text
	message_time = 3.0


# --- Input -----------------------------------------------------------------------

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed and Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
		if not Game.menu_open:
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
		return
	if menu_is_open():
		return
	if event is InputEventMouseMotion:
		var sens := _mouse_sensitivity()
		rotate_y(-event.relative.x * sens)
		var y_delta: float = event.relative.y * sens
		if MenuSettings.invert_y:
			y_delta = -y_delta
		pitch = clampf(pitch - y_delta, -1.45, 1.45)
	elif event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			inventory.cycle(-1)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			inventory.cycle(1)
	for i in Inventory.SLOT_COUNT:
		if event.is_action_pressed("slot_%d" % (i + 1)):
			inventory.select(i)
	if event.is_action_pressed("interact"):
		_try_pickup()
	elif event.is_action_pressed("drop"):
		_drop_selected()
	elif event.is_action_pressed("use"):
		if grabbed:
			_throw_grabbed()
		else:
			_use_selected()
	elif event.is_action_pressed("grab"):
		_toggle_grab()
	elif event.is_action_pressed("flashlight"):
		flashlight.visible = not flashlight.visible


# --- Physics -----------------------------------------------------------------------

## Speed multiplier from carried weight (plus half the mass of a grabbed prop).
func load_factor() -> float:
	var carry := inventory.total_weight() + (grabbed.mass * 0.5 if is_instance_valid(grabbed) else 0.0)
	return clampf(1.0 - maxf(carry - 12.0, 0.0) / 50.0, 0.4, 1.0)


func altitude() -> float:
	return global_position.y - Game.SEA_LEVEL


func _physics_process(delta: float) -> void:
	var y := global_position.y
	var g := Game.gravity_at(y)
	var rho := Game.air_density_at(y)
	var submerged := clampf((Game.SEA_LEVEL - y) / BODY_HEIGHT, 0.0, 1.0)
	swimming = submerged > 0.6
	underwater = camera.global_position.y < Game.SEA_LEVEL - 0.1
	_input_dir = Vector2.ZERO if menu_is_open() else Input.get_vector("left", "right", "backward", "forward")
	var wish := global_transform.basis * Vector3(_input_dir.x, 0.0, -_input_dir.y)
	var was_on_floor := is_on_floor()
	prev_vertical_speed = velocity.y

	if MenuSettings.godmode:
		_fly(delta, wish)
	elif swimming:
		collision_shape.disabled = false
		_swim(delta, g, submerged)
	else:
		collision_shape.disabled = false
		_walk(delta, wish, g, rho, submerged)

	# Quadratic air drag; it fades with air density, so falling from space is fast.
	if not swimming:
		var v := velocity.length()
		if v > 0.01:
			velocity -= velocity / v * minf(AIR_DRAG * rho * v * v * delta, v)

	move_and_slide()
	_push_bodies(delta)
	_update_grab()
	_update_focus()

	if is_on_floor() and not was_on_floor:
		land_velocity -= clampf(-prev_vertical_speed * 0.06, 0.0, 1.4)
	if is_on_floor() and not swimming:
		fuel = minf(fuel + 6.0 * delta, JETPACK_FUEL_MAX)
	if not MenuSettings.godmode and (y < Island.SEABED - 40.0 or Vector2(global_position.x, global_position.z).length() > 1400.0):
		global_position = Vector3(0, Island.PLATEAU_HEIGHT + 0.5, 11)
		velocity = Vector3.ZERO
		say(I18n.t("msg_respawn"))


func _walk(delta: float, wish: Vector3, g: float, rho: float, submerged: float) -> void:
	var lf := load_factor()
	var sprinting := Input.is_action_pressed("sprint") and lf > 0.6 and not menu_is_open()
	var speed := (SPRINT_SPEED if sprinting else WALK_SPEED) * lf * lerpf(1.0, 0.5, submerged / 0.6) * _speed_multiplier()
	var hv := Vector3(velocity.x, 0, velocity.z)
	var accel := GROUND_ACCEL if is_on_floor() else AIR_ACCEL * maxf(rho, 0.1)
	if is_on_floor() or wish.length() > 0.01:
		hv = hv.move_toward(wish * speed, accel * delta)

	jetpack_active = false
	var jump_down := Input.is_action_pressed("jump") and not menu_is_open()
	if not jump_down:
		jet_locked = false
	if is_on_floor():
		if Input.is_action_just_pressed("jump") and not menu_is_open():
			velocity.y = JUMP_VELOCITY * lerpf(0.75, 1.0, lf)
			jet_locked = true
	else:
		velocity.y -= g * delta
		if jump_down and not jet_locked and inventory.has("jetpack") and fuel > 0.0:
			var boost := 2.0 if sprinting or Input.is_action_pressed("sprint") else 1.0
			velocity.y += JETPACK_THRUST * boost * delta
			hv = hv.move_toward(wish * SPRINT_SPEED * 2.0, 8.0 * delta)
			fuel = maxf(fuel - boost * delta, 0.0)
			jetpack_active = true
	velocity.x = hv.x
	velocity.z = hv.z


## Godmode flight: noclip movement, SPACE up / CTRL down, full jetpack fuel.
func _fly(delta: float, wish: Vector3) -> void:
	collision_shape.disabled = true
	fuel = JETPACK_FUEL_MAX
	jetpack_active = false
	var speed := SPRINT_SPEED * 2.5 * _speed_multiplier()
	var hv := Vector3(velocity.x, 0, velocity.z)
	hv = hv.move_toward(wish * speed, 32.0 * delta)
	var vertical := 0.0
	if not menu_is_open():
		if Input.is_action_pressed("jump"):
			vertical += 10.0
		if Input.is_action_pressed("swim_down"):
			vertical -= 10.0
	velocity.x = hv.x
	velocity.z = hv.z
	velocity.y = move_toward(velocity.y, vertical, 40.0 * delta)


func _swim(delta: float, g: float, submerged: float) -> void:
	var carry := inventory.total_weight()
	var buoyancy := g * BODY_BUOYANCY * submerged * BODY_MASS / (BODY_MASS + carry)
	velocity.y += (buoyancy - g) * delta
	var dir := camera.global_transform.basis * Vector3(_input_dir.x, 0.0, -_input_dir.y)
	if not underwater:
		dir.y = maxf(dir.y, 0.0)
	var target := dir * SWIM_SPEED * load_factor()
	velocity.x = move_toward(velocity.x, target.x, 4.0 * delta)
	velocity.z = move_toward(velocity.z, target.z, 4.0 * delta)
	velocity.y += target.y * 4.0 * delta
	if not menu_is_open():
		if Input.is_action_pressed("jump"):
			velocity.y += 8.0 * delta
		if Input.is_action_pressed("swim_down"):
			velocity.y -= 8.0 * delta
	velocity *= maxf(0.0, 1.0 - 2.2 * delta)
	jetpack_active = false


func _push_bodies(delta: float) -> void:
	for i in get_slide_collision_count():
		var c := get_slide_collision(i)
		var body := c.get_collider() as RigidBody3D
		if body and body != grabbed:
			body.apply_impulse(-c.get_normal() * PUSH_FORCE * delta, c.get_position() - body.global_position)


# --- Interaction ---------------------------------------------------------------------

func _target() -> Object:
	return ray.get_collider() if ray.is_colliding() else null


func _update_focus() -> void:
	focus_text = ""
	var t := _target()
	if t == null:
		return
	if t.has_method("pickup_id") and t.pickup_id() != "":
		var id: String = t.pickup_id()
		focus_text = I18n.t("prompt_pickup") % [ItemDB.display_name(id), t.pickup_count(), ItemDB.weight(id) * t.pickup_count()]
	elif t is RigidBody3D and t.has_method("display_name"):
		var key := "prompt_grab" if t.mass <= GRAB_MAX_MASS else "prompt_heavy"
		focus_text = I18n.t(key) % [t.display_name(), t.mass]


func _try_pickup() -> void:
	var t := _target()
	if t == null or not t.has_method("pickup_id") or t.pickup_id() == "":
		return
	var id: String = t.pickup_id()
	var wanted: int = t.pickup_count()
	var added := inventory.add(id, wanted)
	if added == 0:
		say(I18n.t("msg_too_heavy"))
		return
	if t == grabbed:
		grabbed = null
	if added >= wanted:
		t.queue_free()
	else:
		t.count = wanted - added
		t.mass = ItemDB.weight(id) * t.count
		say(I18n.t("msg_too_heavy"))


func _spawn_point() -> Vector3:
	return camera.global_position - camera.global_basis.z * 0.7


func _drop_selected() -> void:
	var id := inventory.take_selected()
	if id != "":
		get_tree().get_first_node_in_group("world").spawn_item(id, 1, _spawn_point(), velocity - camera.global_basis.z * 1.5)


func _use_selected() -> void:
	var id := inventory.selected_id()
	var world := get_tree().get_first_node_in_group("world")
	match ItemDB.use_kind(id):
		"place":
			if ray.is_colliding() and ray.get_collision_normal().y > 0.5 and not (ray.get_collider() is RigidBody3D):
				inventory.take_selected()
				world.spawn_torch(ray.get_collision_point(), ray.get_collision_normal())
			else:
				say(I18n.t("msg_place_ground"))
		"throw":
			inventory.take_selected()
			var mass_kg := ItemDB.weight(id)
			var speed := minf(THROW_IMPULSE / mass_kg, 22.0)
			var prop: PhysicsProp = world.spawn_item(id, 1, _spawn_point(), velocity - camera.global_basis.z * speed)
			prop.angular_velocity = Vector3(randf() - 0.5, randf() - 0.5, randf() - 0.5) * 6.0
			if id == "flare":
				prop.ignite()
		"toggle":
			lantern_on = not lantern_on
			_refresh_hand()
		"passive":
			say(I18n.t("msg_jetpack"))


func _toggle_grab() -> void:
	if grabbed:
		grabbed = null
		return
	var t := _target()
	if t is RigidBody3D:
		if t.mass > GRAB_MAX_MASS:
			say(I18n.t("msg_too_heavy"))
			return
		grabbed = t
		grab_distance = clampf(camera.global_position.distance_to(t.global_position), 1.5, 3.0)


func _update_grab() -> void:
	if grabbed == null:
		return
	if not is_instance_valid(grabbed):
		grabbed = null
		return
	var target := camera.global_position - camera.global_basis.z * grab_distance
	var offset := target - grabbed.global_position
	if offset.length() > 4.0:
		grabbed = null
		return
	# Heavier props lag behind more.
	var stiffness := 14.0 * clampf(10.0 / grabbed.mass, 0.25, 1.0)
	grabbed.linear_velocity = (offset * stiffness + velocity).limit_length(18.0)
	grabbed.angular_velocity *= 0.85


func _throw_grabbed() -> void:
	var body := grabbed
	grabbed = null
	body.apply_central_impulse(-camera.global_basis.z * THROW_IMPULSE * 3.0)


# --- Visuals -------------------------------------------------------------------------

func _refresh_hand() -> void:
	for c in hand.get_children():
		if c != held_light:
			c.queue_free()
	var id := inventory.selected_id()
	if id != "":
		var visual := ItemDB.build_visual(id)
		visual.scale = Vector3.ONE * 0.6
		visual.rotation = Vector3(0.2, 0.3, 0.1)
		hand.add_child(visual)
	held_light.visible = true
	held_light.shadow_enabled = false
	match id:
		"torch":
			held_light.light_color = Color(1.0, 0.6, 0.28)
			held_light.base_energy = 1.8
			held_light.flicker = 0.25
			held_light.omni_range = 9.0
		"lantern":
			held_light.visible = lantern_on
			held_light.light_color = profile.lantern_color if profile != null else Color(1.0, 0.88, 0.65)
			held_light.base_energy = 1.5
			held_light.flicker = 0.03
			held_light.omni_range = 12.0
		_:
			held_light.visible = false


func _process(delta: float) -> void:
	message_time = maxf(message_time - delta, 0.0)
	var hspeed := Vector2(velocity.x, velocity.z).length()
	var grounded := is_on_floor() and not swimming

	# Step-synced bob: one vertical dip per step, one sway per stride. Frequency and
	# amplitude grow with speed; it eases in and out instead of snapping.
	var target_amount := clampf(hspeed / SPRINT_SPEED, 0.0, 1.2) if grounded else 0.0
	bob_amount = lerpf(bob_amount, target_amount, 1.0 - exp(-10.0 * delta))
	bob_phase += delta * PI * (0.9 + hspeed * 0.22)
	var bob_y := cos(bob_phase * 2.0) * BOB_HEIGHT * bob_amount
	var bob_x := sin(bob_phase) * BOB_SWAY * bob_amount
	var roll := sin(bob_phase) * BOB_ROLL * bob_amount
	if swimming and not underwater:
		swim_time += delta
		bob_y += sin(swim_time * 1.7) * 0.06

	# Landing: a damped spring dips the camera proportionally to impact speed.
	land_velocity += (-70.0 * land_offset - 11.0 * land_velocity) * delta
	land_offset += land_velocity * delta

	tilt = lerpf(tilt, -_input_dir.x * 0.025, 1.0 - exp(-8.0 * delta))
	camera.position = Vector3(bob_x, base_camera_y + bob_y + land_offset, 0.0)
	camera.rotation = Vector3(pitch, 0.0, roll + tilt)

	var sprint_t := clampf((hspeed - WALK_SPEED) / (SPRINT_SPEED - WALK_SPEED), 0.0, 1.0) if grounded else 0.0
	var fast_t := clampf(velocity.length() / 60.0, 0.0, 1.0)
	camera.fov = lerpf(camera.fov, base_fov + sprint_t * 7.0 + fast_t * 12.0, 1.0 - exp(-6.0 * delta))
	hand.position = Vector3(0.32 + bob_x * 0.5, -0.3 + bob_y * 0.6 + land_offset * 0.5, -0.55)
