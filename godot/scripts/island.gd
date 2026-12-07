class_name Island
extends Node3D
## Procedural island: heightmap terrain with collision, beaches, a flat plateau
## for the apartment at the origin, a mountain, trees and boulders.

const SIZE := 640.0
const CELLS := 256
const ISLAND_RADIUS := 250.0
const PLATEAU_RADIUS := 24.0
const PLATEAU_HEIGHT := 6.0
const SEABED := -16.0
const PEAK := Vector2(110.0, -90.0)
const PEAK_HEIGHT := 95.0

var noise := FastNoiseLite.new()
var detail := FastNoiseLite.new()
var tree_positions: Array[Vector3] = []


func _init(seed_value := 1337) -> void:
	noise.seed = seed_value
	noise.frequency = 0.006
	noise.fractal_octaves = 4
	detail.seed = seed_value + 1
	detail.frequency = 0.04


func height_at(x: float, z: float) -> float:
	var p := Vector2(x, z)
	var r := p.length()
	var land := 3.0 + (noise.get_noise_2d(x, z) * 0.5 + 0.5) * 28.0 + detail.get_noise_2d(x, z) * 1.2
	var peak_d := p.distance_to(PEAK)
	land += PEAK_HEIGHT * exp(-peak_d * peak_d / (2.0 * 55.0 * 55.0))
	land = lerpf(land, PLATEAU_HEIGHT, 1.0 - smoothstep(PLATEAU_RADIUS, PLATEAU_RADIUS + 18.0, r))
	var coast := ISLAND_RADIUS * (1.0 + 0.18 * noise.get_noise_2d(x * 0.3 + 500.0, z * 0.3 - 200.0))
	return lerpf(land, SEABED, smoothstep(coast * 0.55, coast, r))


func normal_at(x: float, z: float) -> Vector3:
	var e := 1.0
	return Vector3(height_at(x - e, z) - height_at(x + e, z), 2.0 * e, height_at(x, z - e) - height_at(x, z + e)).normalized()


func build() -> void:
	var n := CELLS + 1
	var cell := SIZE / CELLS
	var half := (n - 1) * 0.5
	var heights := PackedFloat32Array()
	heights.resize(n * n)
	for zi in n:
		for xi in n:
			heights[zi * n + xi] = height_at((xi - half) * cell, (zi - half) * cell)

	var verts := PackedVector3Array()
	var normals := PackedVector3Array()
	var colors := PackedColorArray()
	verts.resize(n * n)
	normals.resize(n * n)
	colors.resize(n * n)
	for zi in n:
		for xi in n:
			var i := zi * n + xi
			var h := heights[i]
			var hl := heights[zi * n + maxi(xi - 1, 0)]
			var hr := heights[zi * n + mini(xi + 1, n - 1)]
			var hd := heights[maxi(zi - 1, 0) * n + xi]
			var hu := heights[mini(zi + 1, n - 1) * n + xi]
			var nrm := Vector3(hl - hr, 2.0 * cell, hd - hu).normalized()
			verts[i] = Vector3((xi - half) * cell, h, (zi - half) * cell)
			normals[i] = nrm
			colors[i] = _ground_color(h, nrm.y, verts[i])

	var indices := PackedInt32Array()
	indices.resize(CELLS * CELLS * 6)
	var k := 0
	for zi in CELLS:
		for xi in CELLS:
			var a := zi * n + xi
			var b := a + 1
			var c := a + n
			var d := c + 1
			indices[k] = a; indices[k + 1] = b; indices[k + 2] = c
			indices[k + 3] = b; indices[k + 4] = d; indices[k + 5] = c
			k += 6

	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_INDEX] = indices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var material := StandardMaterial3D.new()
	material.vertex_color_use_as_albedo = true
	material.roughness = 0.95
	var mi := MeshInstance3D.new()
	mi.name = "Terrain"
	mi.mesh = mesh
	mi.material_override = material
	add_child(mi)

	# Uniform scale keeps the heightmap collision well-behaved; heights are divided to match.
	var scaled := PackedFloat32Array()
	scaled.resize(heights.size())
	for i in heights.size():
		scaled[i] = heights[i] / cell
	var shape := HeightMapShape3D.new()
	shape.map_width = n
	shape.map_depth = n
	shape.map_data = scaled
	var body := StaticBody3D.new()
	body.name = "TerrainBody"
	var col := CollisionShape3D.new()
	col.shape = shape
	col.scale = Vector3(cell, cell, cell)
	body.add_child(col)
	add_child(body)

	_scatter_trees()
	_scatter_boulders()


func _ground_color(h: float, up: float, p: Vector3) -> Color:
	var v := detail.get_noise_2d(p.x * 3.0, p.z * 3.0) * 0.05
	var sand := Color(0.84 + v, 0.77 + v, 0.56)
	var wet := Color(0.55, 0.5, 0.38)
	var grass := Color(0.3 + v, 0.5 + v * 1.5, 0.22)
	var rock := Color(0.46 + v, 0.44 + v, 0.42 + v)
	var snow := Color(0.94, 0.95, 0.97)
	var deep := Color(0.1, 0.17, 0.22)
	var c := deep.lerp(wet, smoothstep(-10.0, -2.0, h)).lerp(sand, smoothstep(-2.0, 0.3, h))
	c = c.lerp(grass, smoothstep(1.2, 2.6, h))
	c = c.lerp(rock, maxf(smoothstep(0.86, 0.72, up), smoothstep(55.0, 75.0, h)))
	return c.lerp(snow, smoothstep(85.0, 95.0, h) * smoothstep(0.6, 0.8, up))


func _random_land_point(rng: RandomNumberGenerator, min_h: float, max_h: float, min_up: float) -> Variant:
	for attempt in 20:
		var a := rng.randf() * TAU
		var r := sqrt(rng.randf()) * ISLAND_RADIUS
		var x := cos(a) * r
		var z := sin(a) * r
		if Vector2(x, z).length() < PLATEAU_RADIUS + 10.0:
			continue
		var h := height_at(x, z)
		if h < min_h or h > max_h or normal_at(x, z).y < min_up:
			continue
		return Vector3(x, h, z)
	return null


func _scatter_trees() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 42
	var trunks := MultiMesh.new()
	trunks.transform_format = MultiMesh.TRANSFORM_3D
	trunks.mesh = ItemDB._cyl(0.18, 1.0)
	var crowns := MultiMesh.new()
	crowns.transform_format = MultiMesh.TRANSFORM_3D
	var cone := CylinderMesh.new()
	cone.top_radius = 0.0
	cone.bottom_radius = 1.0
	cone.height = 1.0
	cone.radial_segments = 8
	crowns.mesh = cone
	var transforms: Array[Transform3D] = []
	var crown_transforms: Array[Transform3D] = []
	var body := StaticBody3D.new()
	body.name = "Trees"
	for i in 220:
		var p: Variant = _random_land_point(rng, 2.5, 60.0, 0.85)
		if p == null:
			continue
		var pos: Vector3 = p
		var height := rng.randf_range(4.0, 8.0)
		tree_positions.append(pos)
		transforms.append(Transform3D(Basis().scaled(Vector3(1, height * 0.5, 1)), pos + Vector3(0, height * 0.25, 0)))
		var cw := height * 0.32
		crown_transforms.append(Transform3D(Basis().scaled(Vector3(cw, height * 0.75, cw)), pos + Vector3(0, height * 0.5 + height * 0.375 - 0.3, 0)))
		var col := CollisionShape3D.new()
		var shape := CylinderShape3D.new()
		shape.radius = 0.25
		shape.height = height
		col.shape = shape
		col.position = pos + Vector3(0, height * 0.5, 0)
		body.add_child(col)
	trunks.instance_count = transforms.size()
	crowns.instance_count = crown_transforms.size()
	for i in transforms.size():
		trunks.set_instance_transform(i, transforms[i])
		crowns.set_instance_transform(i, crown_transforms[i])
	var tm := MultiMeshInstance3D.new()
	tm.multimesh = trunks
	tm.material_override = ItemDB.mat(Color(0.36, 0.24, 0.15), 0.95)
	var cm := MultiMeshInstance3D.new()
	cm.multimesh = crowns
	cm.material_override = ItemDB.mat(Color(0.16, 0.36, 0.17), 0.9)
	add_child(tm)
	add_child(cm)
	add_child(body)


func _scatter_boulders() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = ItemDB._sphere(1.0)
	var xforms: Array[Transform3D] = []
	var body := StaticBody3D.new()
	body.name = "Boulders"
	for i in 70:
		var p: Variant = _random_land_point(rng, 0.5, 90.0, 0.6)
		if p == null:
			continue
		var pos: Vector3 = p
		var s := rng.randf_range(0.6, 2.2)
		xforms.append(Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(s * 1.2, s * 0.8, s)), pos))
		var col := CollisionShape3D.new()
		var shape := SphereShape3D.new()
		shape.radius = s * 0.85
		col.shape = shape
		col.position = pos
		body.add_child(col)
	mm.instance_count = xforms.size()
	for i in xforms.size():
		mm.set_instance_transform(i, xforms[i])
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.material_override = ItemDB.mat(Color(0.47, 0.45, 0.43), 0.95)
	add_child(mi)
	add_child(body)


## Finds a beach point by walking outward from the centre along an angle.
func shore_point(angle: float, offset := 0.0) -> Vector3:
	var dir := Vector2(cos(angle), sin(angle))
	var r := PLATEAU_RADIUS + 20.0
	while r < SIZE * 0.5 - 5.0:
		var p := dir * r
		if height_at(p.x, p.y) < 1.0:
			var q := dir * (r + offset)
			return Vector3(q.x, height_at(q.x, q.y), q.y)
		r += 1.0
	return Vector3(dir.x * r, SEABED, dir.y * r)
