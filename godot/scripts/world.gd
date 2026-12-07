extends Node3D
## Sandbox level: a procedural island with water, a day/night sky that fades to
## space with altitude, physics props, and the GLB exported from Blender on a plateau.

const APARTMENT_PATH := "res://assets/models/Apartment.glb"
const STRUCTURE_PATH := "res://assets/models/Structure.glb"
const WATER_SHADER := preload("res://shaders/water.gdshader")

var island: Island
var _seed_value: int = MenuSettings.DEFAULT_ISLAND_SEED
var hud: CanvasLayer
var player: CharacterBody3D
var env: Environment
var sky_mat: ProceduralSkyMaterial
var sun: DirectionalLight3D
var moon: DirectionalLight3D
var stars: MeshInstance3D
var stars_mat: StandardMaterial3D
var water: MeshInstance3D


func _ready() -> void:
	add_to_group("world")
	_build_environment()
	MenuSettings.load_settings()
	_seed_value = MenuSettings.island_seed_value()
	island = Island.new(_seed_value)
	island.name = "Island"
	add_child(island)
	island.build()
	_build_water()
	_build_seabed()
	var base := Vector3(0, Island.PLATEAU_HEIGHT, 0)
	var apartment_loaded := _load_glb(APARTMENT_PATH, base, "ApartmentFromBlender")
	if not apartment_loaded:
		_make_placeholder(base)
	_load_glb(STRUCTURE_PATH, base + Vector3(11, 0, 0), "Structure")
	_scatter_props(base)
	_spawn_player(base + Vector3(0, 0.2, 11))
	_setup_hud(apartment_loaded)
	_update_sky()


func _process(_delta: float) -> void:
	_update_sky()


# --- Sky, sun, stars ---------------------------------------------------------

func _build_environment() -> void:
	sky_mat = ProceduralSkyMaterial.new()
	var sky := Sky.new()
	sky.sky_material = sky_mat
	env = Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.glow_enabled = true
	env.glow_hdr_threshold = 1.4
	env.glow_intensity = 0.5
	env.fog_enabled = true
	var world_env := WorldEnvironment.new()
	world_env.environment = env
	add_child(world_env)

	sun = DirectionalLight3D.new()
	sun.light_color = Color(1.0, 0.95, 0.88)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 120.0
	add_child(sun)
	moon = DirectionalLight3D.new()
	moon.light_color = Color(0.55, 0.65, 0.95)
	moon.rotation_degrees = Vector3(-55, -140, 0)
	add_child(moon)
	_build_stars()


func _build_stars() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 99
	var points := PackedVector3Array()
	var colors := PackedColorArray()
	for i in 2500:
		var dir := Vector3(rng.randf_range(-1, 1), rng.randf_range(0.02, 1), rng.randf_range(-1, 1)).normalized()
		points.append(dir * 3000.0)
		var b := rng.randf_range(0.5, 1.0)
		colors.append(Color(b, b, b * rng.randf_range(0.85, 1.1)))
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_COLOR] = colors
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_POINTS, arrays)
	stars_mat = StandardMaterial3D.new()
	stars_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	stars_mat.vertex_color_use_as_albedo = true
	stars_mat.use_point_size = true
	stars_mat.point_size = 2.0
	stars_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	stars_mat.disable_fog = true
	stars = MeshInstance3D.new()
	stars.mesh = mesh
	stars.material_override = stars_mat
	stars.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(stars)


func _update_sky() -> void:
	var cam := get_viewport().get_camera_3d()
	var cam_pos := cam.global_position if cam else Vector3.ZERO
	var day := Game.daylight()
	var space := Game.space_factor(cam_pos.y)
	var angle := Game.sun_angle()
	var low_sun := (1.0 - smoothstep(0.0, 0.45, absf(sin(angle)))) * float(sin(angle) > -0.15)

	sun.rotation = Vector3(-angle, deg_to_rad(35.0), 0)
	sun.visible = day > 0.0
	sun.light_energy = lerpf(1.0 * day, 1.6 * day, space)
	sun.light_color = Color(1.0, 0.95, 0.88).lerp(Color(1.0, 0.6, 0.35), low_sun * (1.0 - space))
	moon.light_energy = 0.15 * (1.0 - day)
	moon.visible = day < 1.0

	var top := Color(0.01, 0.015, 0.04).lerp(Color(0.22, 0.42, 0.82), day)
	var horizon := Color(0.04, 0.05, 0.09).lerp(Color(0.66, 0.76, 0.9), day)
	horizon = horizon.lerp(Color(0.95, 0.55, 0.3), low_sun * 0.7)
	sky_mat.sky_top_color = top.lerp(Color.BLACK, space)
	sky_mat.sky_horizon_color = horizon.lerp(Color(0.02, 0.04, 0.1), space)
	sky_mat.ground_horizon_color = sky_mat.sky_horizon_color
	sky_mat.ground_bottom_color = Color(0.05, 0.06, 0.08)

	env.ambient_light_color = Color(0.5, 0.55, 0.65).lerp(Color(0.25, 0.3, 0.5), 1.0 - day)
	env.ambient_light_energy = lerpf(0.05, 0.3, day) * (1.0 - space * 0.7)
	if player and player.underwater:
		env.fog_light_color = Color(0.05, 0.25, 0.32) * maxf(day, 0.15)
		env.fog_density = 0.09
	else:
		env.fog_light_color = sky_mat.sky_horizon_color
		env.fog_density = 0.0012 * (1.0 - space)

	stars.global_position = cam_pos
	# Water follows the camera on a 60 m grid so its edge is never reached; waves use world coords.
	water.position = Vector3(snappedf(cam_pos.x, 60.0), Game.SEA_LEVEL, snappedf(cam_pos.z, 60.0))
	stars.visible = maxf(1.0 - day, space) > 0.01
	stars_mat.albedo_color = Color(1, 1, 1, maxf(1.0 - day, space))


# --- Terrain extras ------------------------------------------------------------

func _build_water() -> void:
	var plane := PlaneMesh.new()
	plane.size = Vector2(12000, 12000)
	plane.subdivide_width = 200
	plane.subdivide_depth = 200
	var m := ShaderMaterial.new()
	m.shader = WATER_SHADER
	water = MeshInstance3D.new()
	water.name = "Water"
	water.mesh = plane
	water.material_override = m
	water.position.y = Game.SEA_LEVEL
	water.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(water)
	var floor_plane := PlaneMesh.new()
	floor_plane.size = Vector2(12000, 12000)
	var sea_floor := MeshInstance3D.new()
	sea_floor.name = "SeaFloor"
	sea_floor.mesh = floor_plane
	sea_floor.material_override = ItemDB.mat(Color(0.1, 0.17, 0.22), 1.0)
	sea_floor.position.y = Island.SEABED - 0.3
	sea_floor.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	water.add_child(sea_floor)


func _build_seabed() -> void:
	var body := StaticBody3D.new()
	body.name = "Seabed"
	var col := CollisionShape3D.new()
	col.shape = WorldBoundaryShape3D.new()
	body.add_child(col)
	body.position.y = Island.SEABED
	add_child(body)


func _load_glb(path: String, pos: Vector3, node_name: String) -> bool:
	if not ResourceLoader.exists(path):
		return false
	var packed := load(path) as PackedScene
	if packed == null:
		return false
	var instance := packed.instantiate()
	instance.name = node_name
	instance.position = pos
	add_child(instance)
	print("[Sandbox] Loaded ", path, " with ", instance.get_child_count(), " top-level nodes.")
	return true


func _make_placeholder(base: Vector3) -> void:
	var body := StaticBody3D.new()
	body.name = "ApartmentPlaceholder"
	body.position = base + Vector3(0, 1.5, 0)
	var col := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = Vector3(8, 3, 8)
	col.shape = shape
	body.add_child(col)
	var mesh := MeshInstance3D.new()
	mesh.mesh = ItemDB._box(Vector3(8, 3, 8))
	mesh.material_override = ItemDB.mat(Color(0.4, 0.2, 0.2), 0.9)
	body.add_child(mesh)
	add_child(body)
	var label := Label3D.new()
	label.text = "EXPORT FROM BLENDER"
	label.font_size = 40
	label.position = base + Vector3(0, 3.6, 4.1)
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	add_child(label)


# --- Spawning --------------------------------------------------------------------

func spawn_item(id: String, amount: int, pos: Vector3, velocity := Vector3.ZERO) -> PhysicsProp:
	var def: Dictionary = ItemDB.ITEMS[id]
	var prop := PhysicsProp.new()
	prop.setup(id, amount, def["size"], float(def["weight"]) * amount, def["density"], ItemDB.build_visual(id))
	add_child(prop)
	prop.global_position = pos
	prop.linear_velocity = velocity
	return prop


## Non-pickup props you can push, grab and throw: "crate" floats, "barrel" floats high, "anvil" sinks.
func spawn_prop(kind: String, pos: Vector3) -> PhysicsProp:
	var prop := PhysicsProp.new()
	var visual := Node3D.new()
	match kind:
		"crate":
			var size := Vector3(0.8, 0.8, 0.8)
			ItemDB._part(visual, ItemDB._box(size), ItemDB.mat(Color(0.58, 0.42, 0.24), 0.9))
			ItemDB._part(visual, ItemDB._box(size * Vector3(1.02, 0.18, 1.02)), ItemDB.mat(Color(0.4, 0.28, 0.16), 0.9))
			prop.setup("", 1, size, 20.0, 450.0, visual, "prop_crate")
		"barrel":
			ItemDB._part(visual, ItemDB._cyl(0.3, 0.9), ItemDB.mat(Color(0.2, 0.35, 0.6), 0.6))
			prop.setup("", 1, Vector3(0.6, 0.9, 0.6), 15.0, 250.0, visual, "prop_barrel")
		_:
			ItemDB._part(visual, ItemDB._box(Vector3(0.5, 0.35, 0.3)), ItemDB.mat(Color(0.2, 0.2, 0.22), 0.4))
			prop.setup("", 1, Vector3(0.5, 0.35, 0.3), 35.0, 7800.0, visual, "prop_anvil")
	add_child(prop)
	prop.global_position = pos
	return prop


func spawn_torch(pos: Vector3, normal := Vector3.UP) -> PlacedTorch:
	var torch := PlacedTorch.new()
	add_child(torch)
	torch.global_position = pos
	var up := normal.lerp(Vector3.UP, 0.7).normalized()
	if not up.is_equal_approx(Vector3.UP):
		torch.global_basis = Basis(Vector3.UP.cross(up).normalized(), Vector3.UP.angle_to(up))
	return torch


func _scatter_props(base: Vector3) -> void:
	for i in 4:
		spawn_item("torch", 1, base + Vector3(-3.0 + i * 0.6, 0.5, 14.0))
	spawn_item("lantern", 1, base + Vector3(-5.0, 0.5, 13.0))
	spawn_item("flare", 3, base + Vector3(2.5, 0.5, 14.0))
	spawn_item("jetpack", 1, base + Vector3(5.0, 0.6, 14.0))
	for c in [Vector3(-6, 0.5, 6), Vector3(-6, 1.4, 6), Vector3(-7, 0.5, 7.2), Vector3(7, 0.5, 18)]:
		spawn_prop("crate", base + c)
	spawn_prop("barrel", base + Vector3(-8, 0.6, 9))
	spawn_prop("anvil", base + Vector3(3, 0.4, 18))
	for corner in [Vector3(-10, 0, 10), Vector3(10, 0, 10), Vector3(-10, 0, -10), Vector3(10, 0, -10)]:
		spawn_torch(base + corner)

	var rng := RandomNumberGenerator.new()
	# Seeded by the World Seed menu choice (default keeps the old island).
	rng.seed = _seed_value
	for i in 24:
		var p := island.shore_point(rng.randf() * TAU, rng.randf_range(-6.0, 2.0))
		spawn_item("rock", 1, p + Vector3(0, 0.5, 0))
	for i in 10:
		var a := rng.randf() * TAU
		var kind := "barrel" if i % 3 == 0 else "crate"
		spawn_prop(kind, island.shore_point(a, rng.randf_range(4.0, 14.0)) * Vector3(1, 0, 1) + Vector3(0, 0.5, 0))
	for i in mini(16, island.tree_positions.size()):
		var t: Vector3 = island.tree_positions[i]
		spawn_item("log", 1, t + Vector3(1.2, 0.5, 0.6))


func _spawn_player(pos: Vector3) -> void:
	player = (preload("res://scenes/player.tscn") as PackedScene).instantiate()
	player.position = pos
	add_child(player)


func _setup_hud(apartment_loaded: bool) -> void:
	hud = (preload("res://scenes/hud.tscn") as PackedScene).instantiate()
	add_child(hud)
	hud.set_apartment_status(apartment_loaded)
