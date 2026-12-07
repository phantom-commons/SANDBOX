"""
Build a detailed infected survivor in Blender 3.2 for export to Godot.

Runs in the scene named "Zombie_Work" (created by the MCP call). Everything is
parented to the Zombie_Root Empty. Pivot Empty names match what zombie.gd needs
for animation: Head, LeftArm, RightArm, LeftLeg, RightLeg.

The character faces Blender -Y, which becomes Godot +Z after Y-up export.
"""

import bpy

SCENE_NAME = "Zombie_Work"
COLLECTION_NAME = "SANDBOX_Zombie"
ROOT_NAME = "Zombie_Root"


def material(name, color, roughness=0.9, metallic=0.0, emission=None):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color = (color[0], color[1], color[2], 1.0)
    mat.use_nodes = True
    bsdf = next((node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if emission is not None:
            bsdf.inputs["Emission"].default_value = (emission[0], emission[1], emission[2], 1.0)
            bsdf.inputs["Emission Strength"].default_value = 1.0
    return mat


def link_to(obj, collection):
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    collection.objects.link(obj)


def add_box(name, size, location, mat, parent, collection, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    obj.rotation_euler = rotation
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    obj.data.materials.append(mat)
    link_to(obj, collection)
    obj.parent = parent
    return obj


def add_sphere(name, radius, location, mat, parent, collection, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=radius, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    link_to(obj, collection)
    obj.parent = parent
    return obj


def add_pivot(name, location, parent, collection):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = "SPHERE"
    obj.empty_display_size = 0.12
    obj.location = location
    collection.objects.link(obj)
    obj.parent = parent
    return obj


scene = bpy.data.scenes.get(SCENE_NAME) or bpy.context.scene
collection = bpy.data.collections.get(COLLECTION_NAME)
if collection is None:
    collection = bpy.data.collections.new(COLLECTION_NAME)
    scene.collection.children.link(collection)

for obj in list(collection.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

root = bpy.data.objects.new(ROOT_NAME, None)
root.empty_display_type = "CUBE"
root.empty_display_size = 0.5
root.rotation_euler = (0.04, 0.0, 0.10)  # crooked survivor posture
collection.objects.link(root)

coat = material("ZB_Coat", (0.20, 0.13, 0.09))
coat_inner = material("ZB_CoatLining", (0.42, 0.36, 0.27))
scarf = material("ZB_Scarf", (0.62, 0.13, 0.11))
skin = material("ZB_InfectedSkin", (0.44, 0.53, 0.40))
sock = material("ZB_EyeSocket", (0.03, 0.02, 0.02))
pupil = material("ZB_EyeGlow", (0.55, 0.03, 0.02), 0.3, emission=(0.5, 0.0, 0.0))
wound = material("ZB_Wound", (0.32, 0.02, 0.02), 0.6, emission=(0.08, 0.0, 0.0))
blood = material("ZB_DriedBlood", (0.16, 0.01, 0.01))
tooth = material("ZB_Teeth", (0.80, 0.77, 0.64))
glove = material("ZB_Glove", (0.07, 0.07, 0.08))
hat = material("ZB_Beanie", (0.11, 0.14, 0.19))
pants = material("ZB_Pants", (0.12, 0.13, 0.15))
boot = material("ZB_Boots", (0.06, 0.06, 0.07))

# Coat and torn lining patches on the front (-Y).
add_box("Torso", (0.62, 0.38, 0.86), (0, 0, 1.25), coat, root, collection)
for i in range(5):
    add_box("TornPatch_%02d" % i,
            (0.12 + 0.03 * (i % 3), 0.02, 0.12 + 0.02 * (i % 2)),
            (-0.22 + 0.11 * i, -0.2, 1.02 + 0.1 * (i % 4)),
            skin if i % 2 == 0 else coat_inner, root, collection,
            (0, 0, (-0.2 + 0.1 * i)))
for i in range(3):
    add_box("BloodStreak_%02d" % i, (0.035, 0.02, 0.18 + 0.05 * i),
            (-0.16 + 0.16 * i, -0.205, 1.3), blood, root, collection)

# Scarf and frayed ends.
add_box("Scarf", (0.64, 0.42, 0.17), (0, 0, 1.68), scarf, root, collection)
add_box("ScarfEnd_L", (0.09, 0.08, 0.34), (-0.22, -0.2, 1.45), scarf, root, collection, (0.2, 0, 0.15))
add_box("ScarfEnd_R", (0.08, 0.08, 0.26), (0.24, -0.2, 1.5), scarf, root, collection, (-0.15, 0, -0.2))

# Head pivot and infected face.
head = add_pivot("Head", (0, 0, 1.78), root, collection)
add_sphere("HeadMesh", 0.24, (0, 0, 0.18), skin, head, collection)
add_sphere("Beanie", 0.255, (0, 0, 0.28), hat, head, collection, (1, 1, 0.55))
add_box("BeanieBrim", (0.52, 0.5, 0.09), (0, 0, 0.21), hat, head, collection)
for ex in (-0.09, 0.09):
    add_sphere("EyeSocket_%s" % ex, 0.055, (ex, -0.235, 0.20), sock, head, collection, (1, 0.45, 0.8))
    add_sphere("Pupil_%s" % ex, 0.022, (ex, -0.265, 0.20), pupil, head, collection)
add_sphere("Nose", 0.05, (0, -0.24, 0.13), skin, head, collection, (0.7, 1.2, 0.9))
add_box("Mouth", (0.16, 0.03, 0.08), (0, -0.235, 0.06), wound, head, collection)
for tx in (-0.045, 0.0, 0.045):
    add_box("Tooth_%s" % tx, (0.022, 0.02, 0.03), (tx, -0.255, 0.07), tooth, head, collection)
add_sphere("CheekWound", 0.075, (-0.16, -0.17, 0.12), wound, head, collection, (1, 0.4, 0.75))
for i in range(3):
    add_box("Scratch_%02d" % i, (0.018, 0.015, 0.13),
            (0.09 + 0.035 * i, -0.225, 0.14), blood, head, collection, (0, 0, 0.3 - 0.25 * i))

# Arms with one exposed infected hand.
for side, sign in (("Left", -1), ("Right", 1)):
    arm = add_pivot("%sArm" % side, (sign * 0.42, 0, 1.58), root, collection)
    if side == "Left":
        arm.rotation_euler = (0.25, 0, -0.1)
    add_box("%sSleeve" % side, (0.18, 0.18, 0.66), (0, 0, -0.33), coat, arm, collection)
    add_box("%sTornSleeve" % side, (0.1, 0.02, 0.18), (0, -0.095, -0.35), coat_inner, arm, collection)
    hand_mat = skin if side == "Left" else glove
    add_box("%sHand" % side, (0.19, 0.19, 0.17), (0, 0, -0.7), hand_mat, arm, collection)
    if side == "Left":
        add_box("HandWound", (0.08, 0.02, 0.07), (0, -0.1, -0.68), wound, arm, collection)

# Legs, one slightly bent for a limp.
for side, sign in (("Left", -1), ("Right", 1)):
    leg = add_pivot("%sLeg" % side, (sign * 0.16, 0, 0.86), root, collection)
    if side == "Left":
        leg.rotation_euler = (0.18, 0, 0.05)
    add_box("%sTrouser" % side, (0.2, 0.2, 0.72), (0, 0, -0.36), pants, leg, collection)
    add_box("%sTornTrouser" % side, (0.1, 0.02, 0.18), (0, -0.105, -0.34), coat_inner, leg, collection)
    add_box("%sBoot" % side, (0.23, 0.3, 0.16), (0, -0.05, -0.78), boot, leg, collection)

# Small survivor backpack on the back (+Y).
add_box("Backpack", (0.44, 0.22, 0.5), (0, 0.28, 1.28), coat_inner, root, collection)
add_box("BackpackStrap_L", (0.06, 0.42, 0.5), (-0.2, 0.0, 1.3), glove, root, collection)
add_box("BackpackStrap_R", (0.06, 0.42, 0.5), (0.2, 0.0, 1.3), glove, root, collection)

bpy.ops.object.select_all(action="DESELECT")
root.select_set(True)
bpy.context.view_layer.objects.active = root
print("[Zombie] Built detailed zombie in '%s' scene with %d objects." % (scene.name, len(collection.objects)))
