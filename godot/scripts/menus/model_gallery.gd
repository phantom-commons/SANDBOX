class_name ModelGallery
extends RefCounted

## Loader + bounds helper for .glb models pulled into the Construct room.
## Adapted from UmbralAssets (Godot/Umbral/client/scripts/assets.gd):
## scenes are cached, missing files return null instead of errors, and
## bounds are measured from the real meshes so placement never guesses
## a model's size.

static var _scenes: Dictionary = {}


static func scene_for_path(path: String) -> PackedScene:
	if _scenes.has(path):
		return _scenes[path] as PackedScene
	if not ResourceLoader.exists(path):
		_scenes[path] = null
		return null
	var packed := load(path) as PackedScene
	_scenes[path] = packed
	return packed


static func has_path(path: String) -> bool:
	return scene_for_path(path) != null


static func instantiate_path(path: String) -> Node3D:
	var packed := scene_for_path(path)
	if packed == null:
		return null
	return packed.instantiate() as Node3D


## Combined local-space bounds of every mesh under a node, or an empty
## AABB when the node has no meshes.
static func bounds_of(root: Node) -> AABB:
	var parts: Array = []
	_collect_parts(root, Transform3D.IDENTITY, parts)
	var box := AABB()
	var has_box := false
	for part in parts:
		var mesh_instance := part["mesh_instance"] as MeshInstance3D
		var xform: Transform3D = part["transform"]
		if mesh_instance == null or mesh_instance.mesh == null:
			continue
		var part_box := xform * mesh_instance.mesh.get_aabb()
		box = part_box if not has_box else box.merge(part_box)
		has_box = true
	return box


static func bounds_for_path(path: String) -> AABB:
	var root := instantiate_path(path)
	if root == null:
		return AABB()
	var box := bounds_of(root)
	root.free()
	return box


static func _collect_parts(node: Node, parent: Transform3D, result: Array) -> void:
	var xform := parent
	if node is Node3D:
		xform = parent * (node as Node3D).transform
	if node is MeshInstance3D:
		result.append({"mesh_instance": node, "transform": xform})
	for child in node.get_children():
		_collect_parts(child, xform, result)


static func clear_cache() -> void:
	_scenes.clear()
