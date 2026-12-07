import bpy, math, os
from mathutils import Vector

OUT = r"C:/Path/To/SANDBOX\renders\vagon"
GODOT = r"C:/Path/To/SANDBOX\godot\assets\models"

# ---------------- mannequin ----------------
m = bpy.data.materials.new("MannequinGrey")
m.use_nodes = True
b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
b.inputs["Base Color"].default_value = (0.42, 0.44, 0.48, 1)
b.inputs["Roughness"].default_value = 0.5
m.diffuse_color = (0.42, 0.44, 0.48, 1)

parts = []


def cyl(name, r, z0, z1, x=0.0, y=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=r, depth=(z1 - z0),
                                        location=(x, y, (z0 + z1) * 0.5))
    o = bpy.context.object
    o.name = name
    parts.append(o)
    return o


def sph(name, r, x, y, z):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=10, radius=r,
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
    parts.append(o)
    return o


# 1.75 m standing figure, floor at z=0
sph("head", 0.105, 0, 0, 1.635)
cyl("neck", 0.052, 1.44, 1.535)
box("torso", 0.36, 0.22, 0.44, 0, 0, 1.22)
box("pelvis", 0.34, 0.22, 0.15, 0, 0, 0.945)
for s in (-1, 1):
    cyl("upperarm", 0.055, 1.12, 1.40, 0.235 * s)
    cyl("forearm", 0.047, 0.82, 1.12, 0.235 * s)
    sph("hand", 0.055, 0.235 * s, 0, 0.795)
    cyl("thigh", 0.075, 0.47, 0.92, 0.10 * s)
    cyl("shin", 0.058, 0.07, 0.47, 0.10 * s)
    box("foot", 0.10, 0.25, 0.07, 0.10 * s, -0.055, 0.035)

bpy.ops.object.select_all(action="DESELECT")
for o in parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
man = bpy.context.object
man.name = "ScaleMannequin"
man.data.materials.clear()
man.data.materials.append(m)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

h = max((man.matrix_world @ Vector(c)).z for c in man.bound_box)
print("MANNEQUIN_HEIGHT %.3f" % h)

# export the mannequin on its own for Godot
bpy.ops.object.select_all(action="DESELECT")
man.select_set(True)
bpy.context.view_layer.objects.active = man
bpy.ops.export_scene.gltf(filepath=os.path.join(GODOT, "mannequin_175.glb"),
                          export_format="GLB", use_selection=True)
print("EXPORTED_MANNEQUIN")

# ---------------- render setup ----------------
scn = bpy.context.scene
try:
    scn.render.engine = "BLENDER_EEVEE"
except TypeError:
    scn.render.engine = "BLENDER_EEVEE_NEXT"
scn.render.film_transparent = False
scn.view_settings.exposure = 0.0

w = bpy.data.worlds.new("ScaleWorld")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.03, 0.035, 0.05, 1)
scn.world = w

for i, y in enumerate([-3.75, -2.15, 2.15, 3.75]):
    ld = bpy.data.lights.new("sl%d" % i, "AREA")
    ld.energy = 900.0
    ld.size = 1.4
    ld.size_y = 0.3
    ld.color = (1.0, 0.94, 0.84)
    ob = bpy.data.objects.new("sl%d" % i, ld)
    scn.collection.objects.link(ob)
    ob.location = (0.0, y, 2.82)
    ob.rotation_euler = (math.pi, 0, 0)

cd = bpy.data.cameras.new("SC")
cam = bpy.data.objects.new("SC", cd)
scn.collection.objects.link(cam)
scn.camera = cam


def look(loc, target, lens=24.0):
    cd.type = "PERSP"
    cd.lens = lens
    cam.location = Vector(loc)
    d = (Vector(target) - Vector(loc)).normalized()
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


# 1) exterior side elevation: car + 1.75 m person
man2 = man.copy()
man2.data = man.data.copy()
man2.name = "ScaleMannequinExt"
scn.collection.objects.link(man2)
man2.location = (-2.6, 0.0, 0.0)

man.location = (0.0, -2.2, 0.0)

cd.type = "ORTHO"
cd.ortho_scale = 16.5
cam.location = (-10.0, 0.0, 1.55)
cam.rotation_euler = Vector((1, 0, 0)).to_track_quat("-Z", "Y").to_euler()
scn.render.resolution_x = 1600
scn.render.resolution_y = 700
scn.render.filepath = os.path.join(OUT, "scale_elevation.png")
bpy.ops.render.render(write_still=True)

# 2) interior, eye height, mannequin in the aisle
man2.hide_render = True
scn.render.resolution_x = 1280
scn.render.resolution_y = 720
look((0.0, -4.55, 1.62), (0.0, -1.0, 1.55), 24.0)
scn.render.filepath = os.path.join(OUT, "scale_inside.png")
bpy.ops.render.render(write_still=True)

# 3) interior orthographic elevation (true heights, no perspective)
cd.type = "ORTHO"
cd.ortho_scale = 3.4
cam.location = (0.0, -4.90, 1.5)
cam.rotation_euler = Vector((0, 1, 0)).to_track_quat("-Z", "Y").to_euler()
scn.render.filepath = os.path.join(OUT, "scale_ortho_inside.png")
bpy.ops.render.render(write_still=True)

print("DONE")
