"""
Procedural sculpt pass for the zombie in the open Zombie_Work window.

Adds organic damage to the head and coat: sunken eye sockets, swollen cheek,
drooping jaw, wrinkles, bumps and asymmetrical infection swelling. The head is
left in Sculpt Mode so it can be refined by hand afterwards.

Run once. Re-running skips already sculpted meshes (SB_SCULPTED flag).
"""

import bpy
import bmesh
from math import sin, cos, exp

SCENE_NAME = "Zombie_Work"
TARGETS = ["HeadMesh", "Torso"]


def falloff(distance, radius):
    if distance >= radius:
        return 0.0
    t = 1.0 - distance / radius
    return t * t * (3.0 - 2.0 * t)


def subdivide(mesh, cuts=2):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=cuts, use_grid_fill=True)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def sculpt_head(mesh):
    for vertex in mesh.vertices:
        co = vertex.co
        x, y, z = co.x, co.y, co.z

        # Sunken eyes: push the surface inward (+Y is inward for this model).
        for eye_x in (-0.09, 0.09):
            d = ((x - eye_x) ** 2 + (y + 0.22) ** 2 + (z - 0.02) ** 2) ** 0.5
            co.y += 0.055 * falloff(d, 0.10)

        # Swollen infected cheek on the left side.
        d = ((x + 0.16) ** 2 + (y + 0.17) ** 2 + (z + 0.06) ** 2) ** 0.5
        co.y -= 0.045 * falloff(d, 0.12)
        co.x -= 0.012 * falloff(d, 0.12)

        # Drooping, twisted jaw.
        if z < -0.06:
            amount = min(1.0, (-z - 0.06) / 0.16)
            co.y -= 0.022 * amount
            co.z -= 0.030 * amount
            co.x += 0.018 * amount * (1.0 if x < 0 else -1.0)

        # Nose ridge bump.
        d = (x ** 2 + (y + 0.235) ** 2 + (z + 0.05) ** 2) ** 0.5
        co.y -= 0.022 * falloff(d, 0.07)

        # Wrinkles and infection noise.
        if z > 0.02:
            co.y += 0.006 * sin(x * 26.0 + z * 18.0) * (z / 0.24)
        co.y += 0.009 * sin(x * 19.0 + z * 13.0) * cos(y * 17.0)
        co.x += 0.004 * sin(z * 22.0)


def sculpt_torso(mesh):
    for vertex in mesh.vertices:
        co = vertex.co
        x, y, z = co.x, co.y, co.z

        # Lumpy, uneven infection under the torn coat.
        if y < 0.0:
            co.y -= 0.018 * sin(x * 11.0 + z * 7.0) * cos(z * 9.0)

        # One shoulder swollen, the other collapsed.
        if x < -0.18:
            d = ((x + 0.26) ** 2 + (z - 0.26) ** 2) ** 0.5
            co.y -= 0.035 * falloff(d, 0.18)
            co.z += 0.018 * falloff(d, 0.18)
        elif x > 0.18:
            d = ((x - 0.26) ** 2 + (z - 0.26) ** 2) ** 0.5
            co.y += 0.025 * falloff(d, 0.18)
            co.z -= 0.015 * falloff(d, 0.18)

        # Torn fabric edges pulled outward.
        co.x += 0.006 * sin(z * 15.0 + x * 8.0)
        co.z += 0.005 * sin(x * 17.0)


scene = bpy.data.scenes.get(SCENE_NAME) or bpy.context.scene
bpy.context.window.scene = scene
if bpy.context.object is not None and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

collection = bpy.data.collections["SANDBOX_Zombie"]
for name in TARGETS:
    obj = bpy.data.objects.get(name)
    if obj is None:
        print("[Sculpt] Missing object:", name)
        continue
    if obj.get("SB_SCULPTED"):
        print("[Sculpt] Already sculpted:", name)
        continue
    subdivide(obj.data, cuts=2)
    if name == "HeadMesh":
        sculpt_head(obj.data)
    else:
        sculpt_torso(obj.data)
    obj.data.update()
    obj["SB_SCULPTED"] = True
    print("[Sculpt] Sculpted %s: %d verts." % (name, len(obj.data.vertices)))

# Leave the head ready for manual brush work in Sculpt Mode.
bpy.ops.object.select_all(action="DESELECT")
head = bpy.data.objects.get("HeadMesh")
if head is not None:
    head.select_set(True)
    bpy.context.view_layer.objects.active = head
    try:
        bpy.ops.object.mode_set(mode="SCULPT")
        print("[Sculpt] HeadMesh is now in Sculpt Mode.")
    except Exception as error:
        print("[Sculpt] Could not enter Sculpt Mode:", repr(error))
workspace = bpy.data.workspaces.get("Sculpting")
if workspace is not None:
    bpy.context.window.workspace = workspace
    print("[Sculpt] Switched to Sculpting workspace.")
