"""Stylized low-poly astronaut blockout.

New mesh, not the old retrofit:
- separate Body and Helmet objects.
- Body includes the head/comms cap; Helmet is removable with a pivot at the neck.
- chunky proportions, beveled boxes, no high-res detail.
- exports helmeted, helmetless and helmet-only GLBs.
"""

import bpy
import bmesh
import math

bpy.ops.wm.read_factory_settings(use_empty=True)

BODY = []
HELMET = []


def mat(name, color, metallic=0.0, roughness=0.5, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in b.inputs:
        b.inputs["Coat Weight"].default_value = coat
    return m


def finish(o, material=None, bevel=0.0, segments=2):
    if material is not None:
        o.data.materials.append(material)
    if bevel > 0.0:
        mod = o.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = segments
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return o


def box(name, loc, scale, material, rot=(0, 0, 0), bevel=0.012):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, material, bevel)


def cyl(name, loc, radius, depth, material, rot=(0, 0, 0), vertices=16,
        bevel=0.004, radius2=None):
    if radius2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius,
                                            depth=depth, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius,
                                        radius2=radius2, depth=depth,
                                        location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    return finish(o, material, bevel)


def sph(name, loc, scale, material, segments=20, rings=12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings,
                                        radius=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, material, 0.0)


def cut_below(o, z_local):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    for f in list(bm.faces):
        if f.calc_center_median().z < z_local:
            bm.faces.remove(f)
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


def cap_front(o, y_local):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    for f in list(bm.faces):
        if f.calc_center_median().y > y_local:
            bm.faces.remove(f)
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


def cap(name, loc, scale, z_cut_local, material, segments=24, rings=12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings,
                                        radius=1)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    cut_below(o, z_cut_local)
    o.location = loc
    return finish(o, material, 0.0)


def join_and_rename(parts, name, origin):
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = name
    bpy.context.scene.cursor.location = origin
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    return o


def select_only(objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def export_glb(path, objs):
    select_only(objs)
    bpy.ops.export_scene.gltf(
        filepath=path,
        use_selection=True,
        export_format="GLB",
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
    )
    print("EXPORTED", path)


# ---------------------------------------------------------------- materials
cream = mat("Cream_Armor", (0.82, 0.78, 0.70), 0.0, 0.48, 0.10)
orange = mat("Orange", (0.85, 0.32, 0.05), 0.0, 0.46, 0.10)
purple = mat("Purple_Fabric", (0.22, 0.08, 0.22), 0.0, 0.85)
dark = mat("Dark", (0.07, 0.06, 0.07), 0.0, 0.60)
mauve = mat("Helmet_Mauve", (0.29, 0.12, 0.21), 0.20, 0.35, 0.30)
visor = mat("Visor_OrangeGold", (1.00, 0.44, 0.02), 0.80, 0.18, 1.00)
skin = mat("Skin", (0.76, 0.56, 0.46), 0.0, 0.60)
cap_mat = mat("Comms_Cap", (0.34, 0.34, 0.35), 0.0, 0.90)
red = mat("Red", (0.60, 0.03, 0.03), 0.0, 0.50)

# ---------------------------------------------------------------- body
# pelvis / belt / abdomen / chest
box("Pelvis", (0, 0, 0.99), (0.22, 0.19, 0.16), cream, bevel=0.020)
box("Belt", (0, 0, 1.03), (0.26, 0.21, 0.06), purple, bevel=0.018)
cyl("Abdomen", (0, 0, 1.12), 0.14, 0.20, cream, radius2=0.11)
box("Abdomen_Plate", (0, -0.13, 1.13), (0.16, 0.04, 0.12), cream, bevel=0.010)
cyl("Chest", (0, 0, 1.32), 0.16, 0.30, cream, radius2=0.22)
box("Chest_Plate", (0, -0.17, 1.34), (0.18, 0.05, 0.20), cream, bevel=0.020)
box("Control_Unit", (0, -0.21, 1.36), (0.09, 0.04, 0.10), cream, bevel=0.010)
sph("Button_L", (0.03, -0.235, 1.38), (0.008, 0.008, 0.008), orange)
sph("Button_R", (-0.03, -0.235, 1.38), (0.008, 0.008, 0.008), orange)
box("Red_Switch", (0, -0.24, 1.36), (0.02, 0.01, 0.015), red, bevel=0.003)

# shoulders / arms / hands
sph("Shoulder_L", (0.26, -0.02, 1.47), (0.07, 0.10, 0.075), cream)
sph("Shoulder_R", (-0.26, -0.02, 1.47), (0.07, 0.10, 0.075), cream)
cyl("UpperArm_L", (0.34, 0, 1.31), 0.065, 0.30, cream)
cyl("UpperArm_R", (-0.34, 0, 1.31), 0.065, 0.30, cream)
sph("Elbow_L", (0.34, 0, 1.15), (0.075, 0.075, 0.075), dark)
sph("Elbow_R", (-0.34, 0, 1.15), (0.075, 0.075, 0.075), dark)
cyl("Forearm_L", (0.34, 0, 1.01), 0.060, 0.28, orange)
cyl("Forearm_R", (-0.34, 0, 1.01), 0.060, 0.28, orange)
box("Glove_L", (0.36, -0.04, 0.82), (0.12, 0.15, 0.18), orange, bevel=0.025)
box("Glove_R", (-0.36, -0.04, 0.82), (0.12, 0.15, 0.18), orange, bevel=0.025)
box("Cuff_L", (0.36, -0.04, 0.93), (0.11, 0.14, 0.07), cream, bevel=0.012)
box("Cuff_R", (-0.36, -0.04, 0.93), (0.11, 0.14, 0.07), cream, bevel=0.012)
box("Thumb_L", (0.36, -0.12, 0.82), (0.04, 0.06, 0.10), orange, bevel=0.012)
box("Thumb_R", (-0.36, -0.12, 0.82), (0.04, 0.06, 0.10), orange, bevel=0.012)

# legs / boots
cyl("Thigh_L", (0.13, 0, 0.78), 0.11, 0.42, cream)
cyl("Thigh_R", (-0.13, 0, 0.78), 0.11, 0.42, cream)
sph("Knee_L", (0.14, 0, 0.56), (0.10, 0.10, 0.07), cream)
sph("Knee_R", (-0.14, 0, 0.56), (0.10, 0.10, 0.07), cream)
cyl("Shin_L", (0.14, 0, 0.36), 0.08, 0.36, cream)
cyl("Shin_R", (-0.14, 0, 0.36), 0.08, 0.36, cream)
box("Boot_L", (0.15, 0.03, 0.13), (0.14, 0.24, 0.13), orange, bevel=0.020)
box("Boot_R", (-0.15, 0.03, 0.13), (0.14, 0.24, 0.13), orange, bevel=0.020)
box("Boot_Toe_L", (0.15, 0.10, 0.10), (0.12, 0.10, 0.08), cream, bevel=0.012)
box("Boot_Toe_R", (-0.15, 0.10, 0.10), (0.12, 0.10, 0.08), cream, bevel=0.012)
box("Boot_Sole_L", (0.15, 0.03, 0.05), (0.15, 0.25, 0.04), dark, bevel=0.008)
box("Boot_Sole_R", (-0.15, 0.03, 0.05), (0.15, 0.25, 0.04), dark, bevel=0.008)

# backpack / harness
box("Backpack", (0, 0.17, 1.32), (0.24, 0.15, 0.30), cream, bevel=0.020)
box("Backpack_Panel", (0, 0.27, 1.34), (0.14, 0.03, 0.20), dark, bevel=0.010)
box("Strap_L", (0.10, 0.08, 1.48), (0.06, 0.16, 0.05), orange, bevel=0.010)
box("Strap_R", (-0.10, 0.08, 1.48), (0.06, 0.16, 0.05), orange, bevel=0.010)
box("Harness_L", (0.10, -0.18, 1.36), (0.05, 0.03, 0.20), orange, bevel=0.008)
box("Harness_R", (-0.10, -0.18, 1.36), (0.05, 0.03, 0.20), orange, bevel=0.008)

# handheld device in the right hand
box("Device", (0.40, -0.09, 0.82), (0.09, 0.11, 0.15), cream, bevel=0.010)
cyl("Device_Handle", (0.40, -0.09, 0.92), 0.018, 0.075, dark, vertices=12)
box("Device_Screen", (0.40, -0.155, 0.82), (0.055, 0.01, 0.075), dark, bevel=0.004)

# head / comms cap (part of the body; visible when the helmet is off)
cyl("Neck", (0, 0, 1.60), 0.13, 0.22, skin, vertices=16)
sph("Head", (0, 0, 1.86), (0.26, 0.26, 0.30), skin)
cyl("Neck_Ring", (0, 0, 1.72), 0.15, 0.10, dark, vertices=20)
cap("Comms_Cap", (0, 0, 1.86), (0.275, 0.275, 0.30), 0.08, cap_mat)
cyl("Cap_Band", (0, 0, 1.93), 0.275, 0.030, cap_mat, vertices=24)
box("Cap_Side_L", (0.26, 0, 1.88), (0.024, 0.15, 0.13), cap_mat, bevel=0.008)
box("Cap_Side_R", (-0.26, 0, 1.88), (0.024, 0.15, 0.13), cap_mat, bevel=0.008)
sph("Eye_L", (0.10, -0.26, 1.86), (0.030, 0.014, 0.034), dark)
sph("Eye_R", (-0.10, -0.26, 1.86), (0.030, 0.014, 0.034), dark)
box("Mouth", (0, -0.266, 1.79), (0.070, 0.014, 0.016), dark, bevel=0.002)
sph("Nose", (0, -0.262, 1.83), (0.024, 0.020, 0.040), skin)

# ---------------------------------------------------------------- helmet
dome = cap("Helmet_Dome", (0, 0, 1.90), (0.31, 0.36, 0.40), -0.45, mauve,
               segments=64, rings=32)
for p in dome.data.polygons:
    p.use_smooth = True
box("Visor_Frame", (0, -0.37, 1.90), (0.44, 0.05, 0.32), dark, bevel=0.075)
box("Visor", (0, -0.385, 1.90), (0.38, 0.03, 0.26), visor, bevel=0.055)
sph("Ear_L", (0.28, 0, 1.96), (0.05, 0.075, 0.105), mauve)
sph("Ear_R", (-0.28, 0, 1.96), (0.05, 0.075, 0.105), mauve)
cyl("Top_Dial", (0, 0, 2.31), 0.045, 0.050, orange, vertices=16)
bpy.ops.mesh.primitive_torus_add(major_radius=0.29, minor_radius=0.020,
                                major_segments=24, minor_segments=8,
                                location=(0, 0, 1.49))
helmet_base = bpy.context.object
helmet_base.name = "Helmet_Base"
helmet_base.data.materials.append(orange)
HELMET.append(helmet_base)

# ---------------------------------------------------------------- join
HELMET_NAMES = {
    "Helmet_Dome", "Visor_Frame", "Visor", "Ear_L", "Ear_R", "Top_Dial",
    "Helmet_Base",
}
body_parts = [o for o in bpy.data.objects if o.type == "MESH" and o.name not in HELMET_NAMES]
helmet_parts = [o for o in bpy.data.objects if o.type == "MESH" and o.name in HELMET_NAMES]
print("BODY_PARTS", len(body_parts), "HELMET_PARTS", len(helmet_parts))

body = join_and_rename(body_parts, "Body", (0, 0, 0))
helmet = join_and_rename(helmet_parts, "Helmet", (0, 0, 1.46))

bpy.ops.wm.save_as_mainfile(filepath="space_explorer/working/SpaceExplorer_New.blend")
export_glb("space_explorer/working/SpaceExplorer_New_Helmeted.glb", [body, helmet])
export_glb("space_explorer/working/SpaceExplorer_New_Helmetless.glb", [body])
export_glb("space_explorer/working/SpaceExplorer_New_Helmet.glb", [helmet])
print("DONE")