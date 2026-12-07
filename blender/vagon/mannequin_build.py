"""Build a 1.74 m human scale reference and export it for Godot.

Run: blender -b --factory-startup --python mannequin_build.py
Out: godot/assets/models/mannequin_175.glb
"""
import bpy
import bmesh
import math
import os

GODOT_ASSETS = r"C:/Path/To/SANDBOX\godot\assets\models"

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

parts = []


def cyl(name, r, z0, z1, x=0.0, y=0.0, verts=20):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r,
                                        depth=(z1 - z0),
                                        location=(x, y, (z0 + z1) * 0.5))
    o = bpy.context.object
    o.name = name
    parts.append(o)
    return o


def sph(name, r, x, y, z):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=r,
                                         location=(x, y, z))
    o = bpy.context.object
    o.name = name
    parts.append(o)
    return o


def box(name, sx, sy, sz, x, y, z):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, y, z))
    o = bpy.context.object
    o.name = name
    o.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    parts.append(o)
    return o


# ---- 1.74 m figure, feet on z = 0 ----
sph("head", 0.105, 0.0, 0.0, 1.635)
cyl("neck", 0.050, 1.445, 1.545)
box("torso", 0.34, 0.21, 0.44, 0.0, 0.0, 1.200)
box("pelvis", 0.32, 0.21, 0.15, 0.0, 0.0, 0.935)
for s in (-1, 1):
    sph("shoulder_%d" % s, 0.075, s * 0.165, 0.0, 1.390)
    cyl("upperarm_%d" % s, 0.052, 1.105, 1.390, s * 0.215)
    cyl("forearm_%d" % s, 0.044, 0.805, 1.105, s * 0.215)
    sph("hand_%d" % s, 0.052, s * 0.215, 0.0, 0.780)
    cyl("thigh_%d" % s, 0.072, 0.460, 0.930, s * 0.095)
    cyl("shin_%d" % s, 0.055, 0.065, 0.460, s * 0.095)
    box("foot_%d" % s, 0.105, 0.250, 0.075, s * 0.095, -0.055, 0.038)

bpy.ops.object.select_all(action="DESELECT")
for o in parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
man = bpy.context.object
man.name = "ScaleMannequin"

# weld seams and make every face point outward
bpy.context.view_layer.objects.active = man
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.remove_doubles(threshold=0.0005)
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

mat = bpy.data.materials.new("MannequinGrey")
mat.use_nodes = True
bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
bsdf.inputs["Base Color"].default_value = (0.46, 0.48, 0.52, 1.0)
bsdf.inputs["Roughness"].default_value = 0.55
bsdf.inputs["Metallic"].default_value = 0.0
man.data.materials.clear()
man.data.materials.append(mat)

zs = [v.co.z for v in man.data.vertices]
print("MANNEQUIN_HEIGHT %.3f" % (max(zs) - min(zs)))
print("MANNEQUIN_TRIS", sum(len(p.vertices) - 2 for p in man.data.polygons))

os.makedirs(GODOT_ASSETS, exist_ok=True)
bpy.ops.object.select_all(action="DESELECT")
man.select_set(True)
bpy.context.view_layer.objects.active = man
glb = os.path.join(GODOT_ASSETS, "mannequin_175.glb")
bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB",
                          use_selection=True, export_apply=True,
                          export_yup=True, export_cameras=False,
                          export_lights=False)
print("EXPORTED", glb, os.path.getsize(glb))
