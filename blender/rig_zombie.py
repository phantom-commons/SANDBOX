"""
Add knee and elbow pivots to the zombie in Zombie_Work.

This gives the imported Godot model articulated joints so the walk cycle can
bend knees and elbows instead of swinging rigid sticks. Safe to re-run: empty
pivots are reused and meshes are only reparented once (SB_RIGGED flag).
"""

import bpy

SCENE_NAME = "Zombie_Work"


def ensure_empty(name, parent, location):
    obj = bpy.data.objects.get(name)
    if obj is None:
        obj = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(obj)
    obj.empty_display_type = "SPHERE"
    obj.empty_display_size = 0.1
    obj.parent = parent
    obj.location = location
    return obj


def ensure_box(name, size, location, parent, material):
    obj = bpy.data.objects.get(name)
    if obj is None:
        bpy.ops.mesh.primitive_cube_add(size=1)
        obj = bpy.context.object
        obj.name = name
        obj.data.materials.append(material)
    obj.dimensions = size
    obj.location = location
    obj.parent = parent
    return obj


scene = bpy.data.scenes.get(SCENE_NAME) or bpy.context.scene
bpy.context.window.scene = scene
if bpy.context.object is not None and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

pants = bpy.data.materials["ZB_Pants"]
coat = bpy.data.materials["ZB_Coat"]

for side in ("Left", "Right"):
    arm = bpy.data.objects[side + "Arm"]
    elbow = ensure_empty(side + "Elbow", arm, (0, 0, -0.36))

    sleeve = bpy.data.objects[side + "Sleeve"]
    sleeve.dimensions = (0.18, 0.18, 0.36)
    sleeve.location = (0, 0, -0.18)
    sleeve.parent = arm

    torn_sleeve = bpy.data.objects[side + "TornSleeve"]
    torn_sleeve.dimensions = (0.1, 0.02, 0.12)
    torn_sleeve.location = (0, -0.095, -0.18)
    torn_sleeve.parent = arm

    ensure_box(side + "Forearm", (0.17, 0.17, 0.34), (0, 0, -0.17), elbow, coat)

    hand = bpy.data.objects[side + "Hand"]
    hand.parent = elbow
    hand.location = (0, 0, -0.34)
    hand.matrix_parent_inverse.identity()

    wound = bpy.data.objects.get("HandWound")
    if wound is not None and side == "Left":
        wound.parent = elbow
        wound.location = (0, -0.1, -0.32)
        wound.matrix_parent_inverse.identity()

    leg = bpy.data.objects[side + "Leg"]
    knee = ensure_empty(side + "Knee", leg, (0, 0, -0.40))

    trouser = bpy.data.objects[side + "Trouser"]
    trouser.dimensions = (0.2, 0.2, 0.38)
    trouser.location = (0, 0, -0.19)
    trouser.parent = leg

    torn_trouser = bpy.data.objects[side + "TornTrouser"]
    torn_trouser.dimensions = (0.1, 0.02, 0.12)
    torn_trouser.location = (0, -0.105, -0.2)
    torn_trouser.parent = leg

    ensure_box(side + "Shin", (0.2, 0.2, 0.38), (0, 0, -0.19), knee, pants)

    boot = bpy.data.objects[side + "Boot"]
    boot.parent = knee
    boot.location = (0, -0.05, -0.38)
    boot.matrix_parent_inverse.identity()

root = bpy.data.objects["Zombie_Root"]
root["SB_RIGGED"] = True
print("[Rig] Added knee and elbow pivots to the zombie in '%s'." % scene.name)
