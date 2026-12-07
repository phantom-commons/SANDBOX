class_name ItemDB
extends RefCounted
## Item definitions and procedural visuals. Weight is in kg, density in kg/m^3
## (below 1000 floats in water).

const ITEMS := {
	"torch": {"weight": 0.6, "stack": 10, "use": "place", "density": 700.0, "size": Vector3(0.1, 0.6, 0.1)},
	"lantern": {"weight": 1.5, "stack": 1, "use": "toggle", "density": 1400.0, "size": Vector3(0.22, 0.32, 0.22)},
	"flare": {"weight": 0.3, "stack": 10, "use": "throw", "density": 800.0, "size": Vector3(0.07, 0.3, 0.07)},
	"rock": {"weight": 2.0, "stack": 8, "use": "throw", "density": 2600.0, "size": Vector3(0.28, 0.22, 0.26)},
	"log": {"weight": 4.0, "stack": 5, "use": "throw", "density": 600.0, "size": Vector3(0.22, 0.22, 1.0)},
	"jetpack": {"weight": 8.0, "stack": 1, "use": "passive", "density": 900.0, "size": Vector3(0.45, 0.6, 0.28)},
}


static func exists(id: String) -> bool:
	return ITEMS.has(id)


static func weight(id: String) -> float:
	return float(ITEMS[id]["weight"]) if ITEMS.has(id) else 0.0


static func stack(id: String) -> int:
	return int(ITEMS[id]["stack"]) if ITEMS.has(id) else 1


static func use_kind(id: String) -> String:
	return String(ITEMS[id]["use"]) if ITEMS.has(id) else ""


static func display_name(id: String) -> String:
	return text("item_" + id)


## Looks up the I18n autoload at runtime so this class also compiles in --script tools.
static func text(key: String) -> String:
	var i18n := (Engine.get_main_loop() as SceneTree).root.get_node_or_null("I18n")
	return i18n.t(key) if i18n else key


static func mat(color: Color, roughness := 0.8, emission := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = roughness
	if emission > 0.0:
		m.emission_enabled = true
		m.emission = color
		m.emission_energy_multiplier = emission
	return m


static func _part(parent: Node3D, mesh: Mesh, material: Material, pos := Vector3.ZERO, rot := Vector3.ZERO) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = material
	mi.position = pos
	mi.rotation = rot
	parent.add_child(mi)
	return mi


static func _cyl(radius: float, height: float) -> CylinderMesh:
	var c := CylinderMesh.new()
	c.top_radius = radius
	c.bottom_radius = radius
	c.height = height
	c.radial_segments = 10
	return c


static func _box(size: Vector3) -> BoxMesh:
	var b := BoxMesh.new()
	b.size = size
	return b


static func _sphere(radius: float) -> SphereMesh:
	var s := SphereMesh.new()
	s.radius = radius
	s.height = radius * 2.0
	s.radial_segments = 10
	s.rings = 6
	return s


## Builds the visual for an item, centred on its bounding box.
static func build_visual(id: String) -> Node3D:
	var root := Node3D.new()
	match id:
		"torch":
			_part(root, _cyl(0.025, 0.5), mat(Color(0.4, 0.26, 0.14)), Vector3(0, -0.05, 0))
			_part(root, _cyl(0.04, 0.08), mat(Color(0.2, 0.15, 0.1)), Vector3(0, 0.2, 0))
			_part(root, _sphere(0.05), mat(Color(1.0, 0.55, 0.15), 1.0, 6.0), Vector3(0, 0.27, 0))
		"lantern":
			_part(root, _box(Vector3(0.2, 0.03, 0.2)), mat(Color(0.15, 0.15, 0.17), 0.4), Vector3(0, -0.14, 0))
			_part(root, _box(Vector3(0.2, 0.03, 0.2)), mat(Color(0.15, 0.15, 0.17), 0.4), Vector3(0, 0.12, 0))
			_part(root, _cyl(0.07, 0.22), mat(Color(1.0, 0.85, 0.55), 0.2, 3.0), Vector3(0, -0.01, 0))
			_part(root, _cyl(0.01, 0.06), mat(Color(0.15, 0.15, 0.17)), Vector3(0, 0.16, 0))
		"flare":
			_part(root, _cyl(0.03, 0.28), mat(Color(0.85, 0.1, 0.08), 0.5))
			_part(root, _cyl(0.032, 0.04), mat(Color(0.95, 0.95, 0.9)), Vector3(0, 0.13, 0))
		"rock":
			var r := _part(root, _sphere(0.14), mat(Color(0.42, 0.41, 0.4), 0.95))
			r.scale = Vector3(1.0, 0.78, 0.92)
		"log":
			_part(root, _cyl(0.11, 1.0), mat(Color(0.38, 0.25, 0.14), 0.95), Vector3.ZERO, Vector3(PI / 2.0, 0, 0))
			_part(root, _cyl(0.1, 1.005), mat(Color(0.72, 0.58, 0.38), 0.9), Vector3.ZERO, Vector3(PI / 2.0, 0, 0)).scale = Vector3(0.9, 1.0, 0.9)
		"jetpack":
			_part(root, _box(Vector3(0.3, 0.45, 0.12)), mat(Color(0.25, 0.27, 0.3), 0.5), Vector3(0, 0, 0.06))
			_part(root, _cyl(0.07, 0.5), mat(Color(0.75, 0.75, 0.78), 0.3), Vector3(-0.11, 0, -0.06))
			_part(root, _cyl(0.07, 0.5), mat(Color(0.75, 0.75, 0.78), 0.3), Vector3(0.11, 0, -0.06))
			_part(root, _cyl(0.05, 0.06), mat(Color(0.1, 0.1, 0.1)), Vector3(-0.11, -0.28, -0.06))
			_part(root, _cyl(0.05, 0.06), mat(Color(0.1, 0.1, 0.1)), Vector3(0.11, -0.28, -0.06))
		_:
			_part(root, _box(Vector3(0.2, 0.2, 0.2)), mat(Color(1, 0, 1)))
	return root
