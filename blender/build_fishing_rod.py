"""
Build a classic spinning fishing rod (Blender 5.3) for export to Godot.

Everything is parented to the FishingRod_Root Empty in collection
SANDBOX_FishingRod. The visual mesh is "FishingRod"; the collision proxy is
"FishingRod-col" (Godot collision on import). The rod stands upright: base at
Z=0, tip at ~1.8 m, real-world scale.

Run from the Blender Text Editor, or through MCP:
    exec(compile(open(path, encoding="utf-8").read(), path, "exec"))
"""

import bpy

COLLECTION_NAME = "SANDBOX_FishingRod"
ROOT_NAME = "FishingRod_Root"
VISUAL_NAME = "FishingRod"
COLLIDER_NAME = "FishingRod-col"
BLEND_PATH = r"C:/Path/To/SANDBOX\blender\SANDBOX_fishing_rod.blend"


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


def cork_material():
    mat = new_material("FR_Cork", (0.55, 0.36, 0.18), roughness=0.85)
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 28.0
    noise.inputs["Detail"].default_value = 3.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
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


def add_cylinder(name, radius, depth, z, mat):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=(0, 0, z))
    o = bpy.context.object
    o.name = name
    smooth(o)
    o.data.materials.append(mat)
    return link_to(o, collection)


def add_cone(name, r1, r2, depth, z, mat):
    bpy.ops.mesh.primitive_cone_add(radius1=r1, radius2=r2, depth=depth, location=(0, 0, z))
    o = bpy.context.object
    o.name = name
    smooth(o)
    o.data.materials.append(mat)
    return link_to(o, collection)


def add_torus(name, major, minor, z, mat):
    bpy.ops.mesh.primitive_torus_add(
        mode="MAJOR_MINOR", major_radius=major, minor_radius=minor, location=(0, 0, z)
    )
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
    root.empty_display_size = 0.5
    root.location = (0.0, 0.0, 0.0)

    for obj in list(collection.objects):
        if obj != root and obj.type in {"MESH", "EMPTY", "LIGHT", "CAMERA"}:
            bpy.data.objects.remove(obj, do_unlink=True)

    mat_butt = new_material("FR_ButtCap", (0.025, 0.022, 0.02), roughness=0.9)
    mat_cork = cork_material()
    mat_seat = new_material("FR_Seat", (0.035, 0.035, 0.04), roughness=0.4, metallic=0.2)
    mat_reel = new_material("FR_Reel", (0.06, 0.06, 0.07), roughness=0.3, metallic=0.85)
    mat_graphite = new_material("FR_Graphite", (0.018, 0.02, 0.024), roughness=0.35, metallic=0.85)
    mat_guide = new_material("FR_Guide", (0.5, 0.52, 0.55), roughness=0.25, metallic=1.0)
    mat_line = new_material("FR_Line", (0.015, 0.015, 0.018), roughness=0.6)

    butt = add_cylinder("FR_ButtCap", 0.018, 0.014, 0.007, mat_butt)
    handle = add_cone("FR_Handle", 0.0178, 0.0160, 0.186, 0.107, mat_cork)
    seat = add_cone("FR_ReelSeat", 0.0108, 0.0132, 0.16, 0.28, mat_seat)
    reel = add_cylinder("FR_Reel", 0.0115, 0.20, 0.34, mat_reel)
    spool = add_cylinder("FR_Spool", 0.0095, 0.012, 0.446, mat_reel)
    buttsec = add_cone("FR_ButtSection", 0.0126, 0.0086, 0.90, 0.87, mat_graphite)
    tipsec = add_cone("FR_TipSection", 0.0086, 0.0055, 0.50, 1.55, mat_graphite)
    guides = [
        add_torus("FR_Guide_%02d" % i, 0.0072, 0.0012, z, mat_guide)
        for i, z in enumerate((1.36, 1.46, 1.56, 1.66, 1.76), start=1)
    ]
    line = add_cylinder("FR_Line", 0.0008, 1.348, 1.126, mat_line)

    parts = [butt, handle, seat, reel, spool, buttsec, tipsec, line] + guides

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

    # Keep the saved asset file clean: drop everything outside this collection.
    rod_names = {root.name} | {o.name for o in collection.objects}
    for obj in list(bpy.context.scene.objects):
        if obj.name not in rod_names:
            bpy.data.objects.remove(obj, do_unlink=True)

    return {
        "root": root.name,
        "visual": VISUAL_NAME,
        "collider": COLLIDER_NAME,
        "collection": COLLECTION_NAME,
        "height_m": 1.8,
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
    export_collection("FishingRod", collection)
    bpy.ops.wm.save_as_mainfile(filepath=r"C:/Path/To/SANDBOX\blender\SANDBOX_fishing_rod.blend")
    print("[build_fishing_rod] DONE " + str(info))
