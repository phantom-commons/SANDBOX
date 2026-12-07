class_name ConstructRoom
extends Node3D

## The Construct: an open white plane and a dev panel. Models are pulled in
## from the runtime .glb folder, shown at real scale (or fitted to 2 m), and
## cleared with one button. No walls, ceiling, grid, avatar or scatter.

const FLOOR_SIZE := 200.0
const DISPLAY_POSITION := Vector3(0.0, 0.0, -2.0)

var _dynamic_root: Node3D
var _selected_root: Node3D
var _last_model_size := Vector3.ZERO
var _last_model_path := ""
var _outline_rect: ColorRect
var camera: ConstructCamera


func _ready() -> void:
	add_to_group("ConstructRoom")
	_build_environment()
	_build_room()
	_dynamic_root = Node3D.new()
	_dynamic_root.name = "DynamicProps"
	add_child(_dynamic_root)
	_selected_root = Node3D.new()
	_selected_root.name = "SelectedProp"
	_dynamic_root.add_child(_selected_root)
	_build_outline()
	camera = ConstructCamera.new()
	camera.name = "CameraRig"
	add_child(camera)
	spawn_selected_prop("res://assets/models/mannequin_175.glb")


func get_spawned_count() -> int:
	return 1 if _selected_root != null and _selected_root.get_child_count() > 0 else 0


func spawn_selected_prop(model_path: String, real_scale: bool = true) -> bool:
	for child in _selected_root.get_children():
		child.free()
	_last_model_path = model_path
	_last_model_size = Vector3.ZERO
	var instance := ModelGallery.instantiate_path(model_path)
	if instance == null:
		return false
	var bounds := ModelGallery.bounds_of(instance)
	if bounds.size.length() <= 0.0001:
		instance.queue_free()
		return false
	if real_scale:
		_place_on_ground(instance, DISPLAY_POSITION, 0.0)
	else:
		_fit_to_ground(instance, DISPLAY_POSITION, 2.0)
	_selected_root.add_child(instance)
	_last_model_size = bounds.size
	if camera != null:
		camera.frame_model(instance)
	return true


func clear_spawned() -> void:
	for child in _dynamic_root.get_children():
		child.free()
	if camera != null:
		camera.frame_clear()


func get_last_model_size() -> Vector3:
	return _last_model_size


func get_last_model_path() -> String:
	return _last_model_path


func _place_on_ground(instance: Node3D, ground_position: Vector3, top_y: float = 0.0) -> void:
	var bounds := ModelGallery.bounds_of(instance)
	if bounds.size.length() <= 0.0001:
		return
	instance.position = ground_position + Vector3(
		-bounds.get_center().x,
		top_y - bounds.position.y,
		-bounds.get_center().z
	)


func _fit_to_ground(instance: Node3D, ground_position: Vector3, max_dimension: float) -> void:
	var bounds := ModelGallery.bounds_of(instance)
	if bounds.size.length() <= 0.0001:
		instance.position = ground_position
		return
	var largest := maxf(bounds.size.x, maxf(bounds.size.y, bounds.size.z))
	var scale_factor := clampf(max_dimension / largest, 0.05, 5.0)
	instance.scale = Vector3.ONE * scale_factor
	var scaled_bounds := AABB(bounds.position * scale_factor, bounds.size * scale_factor)
	instance.position = ground_position + Vector3(
		-scaled_bounds.get_center().x,
		-scaled_bounds.position.y,
		-scaled_bounds.get_center().z
	)


func _build_environment() -> void:
	var environment := Environment.new()
	environment.background_mode = Environment.BG_COLOR
	environment.background_color = Color(0.72, 0.74, 0.77)
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color(1.0, 1.0, 1.0)
	environment.ambient_light_energy = 1.0
	environment.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	environment.fog_enabled = false

	var world_environment := WorldEnvironment.new()
	world_environment.environment = environment
	add_child(world_environment)

	var sun := DirectionalLight3D.new()
	sun.name = "Sun"
	sun.rotation_degrees = Vector3(-52.0, -32.0, 0.0)
	sun.light_color = Color(1.0, 0.99, 0.97)
	sun.light_energy = 1.0
	sun.shadow_enabled = true
	add_child(sun)

	for offset in [Vector3(-4.0, 6.2, -3.0), Vector3(4.0, 6.2, -3.0)]:
		var light := OmniLight3D.new()
		light.position = offset
		light.light_color = Color(1.0, 1.0, 0.99)
		light.light_energy = 0.7
		light.omni_range = 12.0
		light.shadow_enabled = false
		add_child(light)


func _make_grid_material() -> ShaderMaterial:
	# World-space 1 m grid: 1 m squares, darker 10 m lines every 10 m.
	# It uses world XZ, so it stays aligned no matter where the model is.
	var shader := Shader.new()
	shader.code = """
shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx, cull_back;

uniform vec3 base_dark : source_color = vec3(0.18, 0.19, 0.20);
uniform vec3 base_light : source_color = vec3(0.24, 0.25, 0.27);
uniform vec3 line_color : source_color = vec3(0.40, 0.42, 0.44);
uniform vec3 major_line_color : source_color = vec3(0.05, 0.05, 0.05);

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 g = world_pos.xz;
	vec2 f = fract(g);
	vec2 d = min(f, 1.0 - f);
	float line1 = 1.0 - smoothstep(0.0, 0.012, min(d.x, d.y));

	vec2 f10 = fract(g / 10.0);
	vec2 d10 = min(f10, 1.0 - f10);
	float line10 = 1.0 - smoothstep(0.0, 0.03, min(d10.x, d10.y));

	float checker = mod(floor(g.x) + floor(g.y), 2.0);
	vec3 col = mix(base_dark, base_light, checker);
	col = mix(col, line_color, line1);
	col = mix(col, major_line_color, line10);

	ALBEDO = col;
	ROUGHNESS = 0.82;
	SPECULAR = 0.25;
}
"""
	var material := ShaderMaterial.new()
	material.shader = shader
	return material


func _build_room() -> void:
	var room := Node3D.new()
	room.name = "GridRoom"
	add_child(room)

	# Large floor with a procedural 1 m grid and collision. The visual
	# plane is separate from the collider so the grid uses world coordinates.
	var floor_visual := MeshInstance3D.new()
	var floor_plane := PlaneMesh.new()
	floor_plane.size = Vector2(FLOOR_SIZE, FLOOR_SIZE)
	floor_visual.mesh = floor_plane
	floor_visual.material_override = _make_grid_material()
	floor_visual.position = Vector3(0.0, 0.01, 0.0)
	room.add_child(floor_visual)

	var floor_body := StaticBody3D.new()
	floor_body.name = "Floor"
	var floor_collider := CollisionShape3D.new()
	var floor_shape := BoxShape3D.new()
	floor_shape.size = Vector3(FLOOR_SIZE, 0.24, FLOOR_SIZE)
	floor_collider.shape = floor_shape
	floor_collider.position = Vector3(0.0, -0.12, 0.0)
	floor_body.add_child(floor_collider)
	room.add_child(floor_body)


func _build_outline() -> void:
	var canvas := CanvasLayer.new()
	canvas.layer = 1
	add_child(canvas)

	var rect := ColorRect.new()
	rect.name = "OutlineFilter"
	rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	rect.mouse_filter = Control.MOUSE_FILTER_IGNORE

	var shader := Shader.new()
	shader.code = """
shader_type canvas_item;

uniform sampler2D screen_texture : hint_screen_texture;
uniform float strength : hint_range(0.0, 4.0) = 1.6;
uniform float threshold : hint_range(0.0, 1.0) = 0.04;

void fragment() {
	vec3 current = texture(screen_texture, SCREEN_UV).rgb;
	float luma_current = dot(current, vec3(0.299, 0.587, 0.114));
	float luma_left = dot(texture(screen_texture, SCREEN_UV + vec2(-1.0 / 1024.0, 0.0)).rgb, vec3(0.299, 0.587, 0.114));
	float luma_right = dot(texture(screen_texture, SCREEN_UV + vec2(1.0 / 1024.0, 0.0)).rgb, vec3(0.299, 0.587, 0.114));
	float luma_up = dot(texture(screen_texture, SCREEN_UV + vec2(0.0, -1.0 / 1024.0)).rgb, vec3(0.299, 0.587, 0.114));
	float luma_down = dot(texture(screen_texture, SCREEN_UV + vec2(0.0, 1.0 / 1024.0)).rgb, vec3(0.299, 0.587, 0.114));
	float average = (luma_left + luma_right + luma_up + luma_down) * 0.25;
	float edge = abs(luma_current - average);
	float outline = smoothstep(threshold, threshold + 0.06, edge);
	vec3 result = mix(current, vec3(0.0), outline * 0.85 * strength);
	COLOR = vec4(result, 1.0);
}
"""
	var material := ShaderMaterial.new()
	material.shader = shader
	rect.material = material
	canvas.add_child(rect)
	_outline_rect = rect


func set_outline_enabled(value: bool) -> void:
	if _outline_rect != null:
		_outline_rect.visible = value


func _material(color: Color, roughness: float) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	material.roughness = roughness
	return material
