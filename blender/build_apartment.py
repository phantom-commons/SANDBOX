"""
Build a small apartment shell in Blender 3.2.

Everything is parented to a single Empty (Apartment_Root), so moving that one
object moves the whole apartment. Mesh names ending in -col become collision
shapes when the GLB is imported into Godot 4.

Run from the Blender Text Editor, or through MCP:
    exec(compile(open(path, encoding="utf-8").read(), path, "exec"))
"""

import bpy

COLLECTION_NAME = "SANDBOX_Apartment"
ROOT_NAME = "Apartment_Root"


def new_material(name, color, roughness=0.8):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color = (color[0], color[1], color[2], 1.0)
    mat.use_nodes = True
    bsdf = next((node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def ensure_collection():
    collection = bpy.data.collections.get(COLLECTION_NAME)
    if collection is None:
        collection = bpy.data.collections.new(COLLECTION_NAME)
        bpy.context.scene.collection.children.link(collection)
    return collection


def clear_generated(collection, root):
    for obj in list(collection.objects):
        if obj != root:
            bpy.data.objects.remove(obj, do_unlink=True)


def add_box(name, size, location, material, collection, parent, collider=True):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name + ("-col" if collider else "")
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    for old_collection in list(obj.users_collection):
        old_collection.objects.unlink(obj)
    collection.objects.link(obj)
    obj.parent = parent
    return obj


def build():
    collection = ensure_collection()
    root = bpy.data.objects.get(ROOT_NAME)
    if root is None:
        root = bpy.data.objects.new(ROOT_NAME, None)
        collection.objects.link(root)
    root.empty_display_type = "CUBE"
    root.empty_display_size = 0.6
    root.location = (0.0, 0.0, 0.0)
    clear_generated(collection, root)

    wall_mat = new_material("SB_Wall", (0.72, 0.68, 0.60))
    floor_mat = new_material("SB_Floor", (0.38, 0.31, 0.24))
    roof_mat = new_material("SB_Roof", (0.30, 0.33, 0.38))
    glass_mat = new_material("SB_Glass", (0.06, 0.10, 0.14), 0.25)
    wood_mat = new_material("SB_Wood", (0.42, 0.27, 0.15))

    # Floor and ceiling.
    add_box("Floor", (8, 8, 0.2), (0, 0, -0.1), floor_mat, collection, root)
    add_box("Roof", (8.2, 8.2, 0.15), (0, 0, 3.08), roof_mat, collection, root, False)

    # Walls. South wall has a 1.6 m door opening.
    add_box("Wall_North", (8, 0.2, 3), (0, 4, 1.5), wall_mat, collection, root)
    add_box("Wall_East", (0.2, 8, 3), (4, 0, 1.5), wall_mat, collection, root)
    add_box("Wall_West", (0.2, 8, 3), (-4, 0, 1.5), wall_mat, collection, root)
    add_box("Wall_South_Left", (3.2, 0.2, 3), (-2.4, -4, 1.5), wall_mat, collection, root)
    add_box("Wall_South_Right", (3.2, 0.2, 3), (2.4, -4, 1.5), wall_mat, collection, root)
    add_box("Wall_South_Lintel", (1.6, 0.2, 0.8), (0, -4, 2.6), wall_mat, collection, root)

    # Two windows on the north wall (visual only, no collider).
    for x in (-2.2, 2.2):
        add_box("Window", (1.6, 0.06, 1.2), (x, 3.88, 1.8), glass_mat, collection, root, False)

    # Simple furniture: table, chair and a rug.
    add_box("Table_Top", (1.8, 0.9, 0.1), (0, 1.0, 0.78), wood_mat, collection, root, False)
    for dx in (-0.75, 0.75):
        for dy in (-0.35, 0.35):
            add_box("Table_Leg", (0.09, 0.09, 0.75), (dx, 1.0 + dy, 0.38), wood_mat, collection, root, False)
    add_box("Chair_Seat", (0.55, 0.55, 0.08), (0, 2.1, 0.48), wood_mat, collection, root, False)
    add_box("Chair_Back", (0.55, 0.08, 0.6), (0, 2.35, 0.8), wood_mat, collection, root, False)
    add_box("Rug", (3.0, 2.2, 0.02), (0, 0.8, 0.01), floor_mat, collection, root, False)

    # Preview light in Blender; the GLB exporter skips lights.
    light_data = bpy.data.lights.new("SB_Preview_Light", type="POINT")
    light_data.energy = 250
    light = bpy.data.objects.new("Preview_Light", light_data)
    light.location = (0, 0, 2.6)
    light.parent = root
    collection.objects.link(light)

    bpy.ops.object.select_all(action="DESELECT")
    root.select_set(True)
    bpy.context.view_layer.objects.active = root
    print("[Sandbox] Built apartment in collection '%s' with %d objects." % (COLLECTION_NAME, len(collection.objects)))
    return root


build()
