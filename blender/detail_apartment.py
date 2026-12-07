"""
Add architectural detail to the SANDBOX apartment in the live Blender session.

Safe to re-run: only objects whose names start with "D_" are replaced.
Everything is parented to Apartment_Root, so one transform still moves the
whole building. Meshes named with -col generate Godot collision shapes.
"""

import bpy

COLLECTION_NAME = "SANDBOX_Apartment"
ROOT_NAME = "Apartment_Root"
PREFIX = "D_"


def material(name, color, roughness=0.8, metallic=0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color = (color[0], color[1], color[2], 1.0)
    mat.use_nodes = True
    bsdf = next((node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat


def remove_previous_details(collection):
    for obj in list(collection.objects):
        if obj.name.startswith(PREFIX):
            bpy.data.objects.remove(obj, do_unlink=True)


def add_box(name, size, location, mat, collider=False):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = PREFIX + name + ("-col" if collider else "")
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    collection.objects.link(obj)
    obj.parent = root
    return obj


def add_cylinder(name, radius, height, location, mat, collider=False):
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=radius, depth=height, location=location)
    obj = bpy.context.object
    obj.name = PREFIX + name + ("-col" if collider else "")
    obj.data.materials.append(mat)
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    collection.objects.link(obj)
    obj.parent = root
    return obj


collection = bpy.data.collections[COLLECTION_NAME]
root = bpy.data.objects[ROOT_NAME]
remove_previous_details(collection)

trim = material("SB_Trim", (0.26, 0.16, 0.10))
tile = material("SB_Tile", (0.66, 0.73, 0.76), 0.45)
fabric = material("SB_Fabric", (0.46, 0.18, 0.14), 0.95)
metal = material("SB_Metal", (0.38, 0.41, 0.45), 0.35, 0.7)
screen = material("SB_Screen", (0.02, 0.03, 0.04), 0.2)
lamp = material("SB_Lamp", (1.0, 0.82, 0.48), 0.4)
pale = material("SB_PaleWood", (0.62, 0.48, 0.30))

# --- Interior partitions with door openings --------------------------------
for side in (-1, 1):
    x = 1.2 * side
    add_box("Partition_%s_A" % side, (0.12, 1.05, 3), (x, 0.525, 1.5), trim, True)
    add_box("Partition_%s_B" % side, (0.12, 2.05, 3), (x, 2.975, 1.5), trim, True)
    add_box("Partition_%s_Lintel" % side, (0.12, 0.9, 0.7), (x, 1.5, 2.65), trim, True)

# --- Door and window frames -------------------------------------------------
add_box("DoorFrame_Left", (0.08, 0.12, 2.2), (-0.85, -4.0, 1.1), trim)
add_box("DoorFrame_Right", (0.08, 0.12, 2.2), (0.85, -4.0, 1.1), trim)
add_box("DoorFrame_Top", (1.78, 0.12, 0.1), (0, -4.0, 2.25), trim)

for wx in (-2.2, 2.2):
    tag = "L" if wx < 0 else "R"
    add_box("WindowFrame_%s_Left" % tag, (0.08, 0.1, 1.3), (wx - 0.8, 3.9, 1.8), trim)
    add_box("WindowFrame_%s_Right" % tag, (0.08, 0.1, 1.3), (wx + 0.8, 3.9, 1.8), trim)
    add_box("WindowFrame_%s_Top" % tag, (1.7, 0.1, 0.08), (wx, 3.9, 2.42), trim)
    add_box("WindowFrame_%s_Bottom" % tag, (1.7, 0.1, 0.08), (wx, 3.9, 1.18), trim)
    add_box("WindowFrame_%s_Mullion" % tag, (0.06, 0.1, 1.2), (wx, 3.9, 1.8), trim)

# --- Baseboards and exterior cornice ---------------------------------------
add_box("Base_North", (7.6, 0.05, 0.16), (0, 3.85, 0.08), trim)
add_box("Base_South_L", (3.1, 0.05, 0.16), (-2.4, -3.85, 0.08), trim)
add_box("Base_South_R", (3.1, 0.05, 0.16), (2.4, -3.85, 0.08), trim)
add_box("Base_East", (0.05, 7.6, 0.16), (3.85, 0, 0.08), trim)
add_box("Base_West", (0.05, 7.6, 0.16), (-3.85, 0, 0.08), trim)

for y in (-4.08, 4.08):
    add_box("Cornice_NS_%s" % y, (8.4, 0.12, 0.12), (0, y, 2.98), trim)
for x in (-4.08, 4.08):
    add_box("Cornice_EW_%s" % x, (0.12, 8.4, 0.12), (x, 0, 2.98), trim)

# --- New York fire escape on the east wall ---------------------------------
add_box("FireEscape_Platform", (1.3, 2.4, 0.08), (4.7, 1.5, 2.05), metal)
for y in (0.35, 2.65):
    add_box("FireEscape_Post_%s" % y, (0.07, 0.07, 1.1), (5.25, y, 2.6), metal)
add_box("FireEscape_Rail", (0.07, 2.4, 0.07), (5.25, 1.5, 3.1), metal)
for z in (0.45, 0.85, 1.25, 1.65):
    add_box("FireEscape_Rung_%s" % z, (0.06, 0.55, 0.05), (4.7, 0.65, z), metal)
add_box("FireEscape_Rail_L", (0.06, 0.06, 2.0), (4.7, 0.35, 1.1), metal)
add_box("FireEscape_Rail_R", (0.06, 0.06, 2.0), (4.7, 0.95, 1.1), metal)

# --- Entry steps and bins ---------------------------------------------------
add_box("Step_1", (2.2, 0.5, 0.12), (0, -4.35, -0.04), tile)
add_box("Step_2", (2.6, 0.5, 0.12), (0, -4.85, -0.1), tile)
for bx in (-2.4, 2.4):
    add_cylinder("Bin_%s" % bx, 0.25, 0.55, (bx, -4.6, 0.27), metal)

# --- Kitchen (west room) ----------------------------------------------------
add_box("Kitchen_Counter", (0.75, 2.6, 0.85), (-3.35, 2.2, 0.43), pale)
add_box("Kitchen_CounterTop", (0.8, 2.7, 0.06), (-3.35, 2.2, 0.89), tile)
add_box("Kitchen_Sink", (0.5, 0.7, 0.02), (-3.35, 2.4, 0.93), metal)
add_box("Kitchen_Cabinets", (0.45, 2.6, 0.55), (-3.5, 2.2, 1.75), pale)

# --- Bedroom (east room) ----------------------------------------------------
add_box("Bed_Frame", (1.9, 2.1, 0.25), (2.6, 2.3, 0.3), trim)
add_box("Bed_Mattress", (1.75, 1.95, 0.22), (2.6, 2.3, 0.54), tile)
add_box("Bed_Pillow", (0.75, 0.42, 0.12), (2.6, 1.55, 0.71), fabric)

# --- Living area (south) ----------------------------------------------------
add_box("Sofa_Seat", (2.0, 0.85, 0.4), (0, -2.4, 0.26), fabric)
add_box("Sofa_Back", (2.0, 0.16, 0.72), (0, -2.82, 0.62), fabric)
add_box("Sofa_Arm_L", (0.16, 0.85, 0.52), (-0.92, -2.4, 0.42), fabric)
add_box("Sofa_Arm_R", (0.16, 0.85, 0.52), (0.92, -2.4, 0.42), fabric)
add_box("TV", (0.07, 1.25, 0.72), (-3.8, -1.5, 1.25), screen)
add_box("TV_Stand", (0.5, 0.6, 0.42), (-3.5, -1.5, 0.21), pale)

# --- Bookshelf and lamp -----------------------------------------------------
add_box("Bookshelf", (1.0, 0.3, 1.8), (0, 3.62, 0.9), trim)
for z in (0.4, 0.9, 1.4):
    add_box("Bookshelf_Shelf_%s" % z, (1.0, 0.32, 0.05), (0, 3.62, z), pale)
add_cylinder("FloorLamp_Pole", 0.05, 1.4, (2.0, -2.6, 0.7), metal)
add_cylinder("FloorLamp_Shade", 0.24, 0.26, (2.0, -2.6, 1.5), lamp)

print("[Sandbox] Detailed apartment: %d objects in '%s'." % (len(collection.objects), COLLECTION_NAME))
