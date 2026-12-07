"""
Build a yellow industrial/construction work light (Blender 5.3) for export to Godot.

Everything is parented to the IndustrialLight_Root Empty in collection
SANDBOX_IndustrialLight. The visual mesh is "IndustrialLight"; the collision
proxy is "IndustrialLight-col" (Godot collision on import). The light stands
upright: base at Z=0, top ~0.27 m, plus a rear gas cylinder for the fill-up.

Run from the Blender Text Editor, or through MCP:
    exec(compile(open(path, encoding="utf-8").read(), path, "exec"))
"""

import bpy

COLLECTION_NAME = "SANDBOX_IndustrialLight"
ROOT_NAME = "IndustrialLight_Root"
VISUAL_NAME = "IndustrialLight"
COLLIDER_NAME = "IndustrialLight-col"
BLEND_PATH = r"C:/Path/To/SANDBOX\blender\Sandbox_industrial_light.blend"


def new_material(name, color, roughness=0.8, metallic=0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color = (color[0], color[1], color[2], 1.0)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


def smooth(obj):
    if obj.type == "MESH":
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj


def link_to(obj, collection):
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    collection.objects.link(obj)
    return obj


def add_cylinder(name, radius, depth, z, mat, location=(0.0, 0.0), rotation=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=(location[0], location[1], z), rotation=rotation)
    o = bpy.context.object
    o.name = name
    smooth(o)
    o.data.materials.append(mat)
    return link_to(o, collection)


def build():
    global collection
    collection = bpy.data.collections.get(COLLECTION_NAME)
    if collection is None:
        collection = bpy.data.collections.new(COLLECTION_NAME)
        bpy.context.scene.collection.children.link(collection)

    root = bpy.data.objects.get(ROOT_NAME)
    if root is None or root.name not in collection.objects:
        root = bpy.data.objects.new(ROOT_NAME, None)
        collection.objects.link(root)
    root.empty_display_type = "CUBE"
    root.empty_display_size = 0.2
    root.location = (0.0, 0.0, 0.0)

    for obj in list(collection.objects):
        if obj != root and obj.type in {"MESH", "EMPTY", "LIGHT", "CAMERA"}:
            bpy.data.objects.remove(obj, do_unlink=True)

    mat_yellow = new_material("IL_Yellow", (0.85, 0.6, 0.02), roughness=0.35, metallic=0.6)
    mat_black = new_material("IL_Black", (0.02, 0.02, 0.025), roughness=0.4, metallic=0.2)
    mat_red = new_material("IL_Red", (0.55, 0.02, 0.02), roughness=0.3)
    mat_gas = new_material("IL_Gas", (0.55, 0.57, 0.6), roughness=0.3, metallic=0.9)

    parts = []
    parts.append(add_cylinder("IL_Housing", 0.085, 0.16, 0.08, mat_yellow))          # z 0..0.16
    parts.append(add_cylinder("IL_Head", 0.095, 0.06, 0.19, mat_black))            # z 0.16..0.22
    parts.append(add_cylinder("IL_Top", 0.05, 0.05, 0.245, mat_black))            # z 0.22..0.27
    parts.append(add_cylinder("IL_RedButton", 0.022, 0.015, 0.19, mat_red, location=(0.0, -0.1025, 0.0)))  # front -Y
    for i, x in enumerate((-0.025, 0.0, 0.025)):
        parts.append(add_cylinder("IL_Button_%d" % i, 0.012, 0.01, 0.06, mat_black, location=(x, -0.09, 0.0)))
    lever = add_cylinder("IL_Lever", 0.008, 0.025, 0.10, mat_black, location=(0.0975, 0.0), rotation=(0.0, 1.5708, 0.0))
    parts.append(lever)
    parts.append(add_cylinder("IL_GasCan", 0.035, 0.22, 0.11, mat_gas, location=(0.0, 0.14, 0.0)))  # rear

    part_names = [p.name for p in parts]

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    visual = bpy.context.object
    visual.name = VISUAL_NAME
    visual.data.name = VISUAL_NAME
    for c in list(visual.users_collection):
        c.objects.unlink(visual)
    collection.objects.link(visual)
    visual.parent = root

    coll = visual.copy()
    coll.data = visual.data.copy()
    coll.name = COLLIDER_NAME
    coll.data.name = COLLIDER_NAME
    coll.data.materials.clear()
    for c in list(coll.users_collection):
        c.objects.unlink(coll)
    collection.objects.link(coll)
    coll.parent = root

    rod_names = {root.name} | {o.name for o in collection.objects}
    for obj in list(bpy.context.scene.objects):
        if obj.name not in rod_names:
            bpy.data.objects.remove(obj, do_unlink=True)

    return {
        "root": root.name,
        "visual": VISUAL_NAME,
        "collider": COLLIDER_NAME,
        "collection": COLLECTION_NAME,
        "height_m": 0.27,
        "base_z": 0.0,
        "parts": part_names,
    }


if __name__ == "__main__":
    import os
    import sys

    SANDBOX = r"C:/Path/To/SANDBOX"
    sys.path.insert(0, os.path.join(SANDBOX, "blender"))
    from export_to_godot import export_collection

    info = build()
    export_collection("IndustrialLight", collection)
    bpy.ops.wm.save_as_mainfile(filepath=r"C:/Path/To/SANDBOX\blender\Sandbox_industrial_light.blend")
    print("[build_industrial_light] DONE " + str(info))
