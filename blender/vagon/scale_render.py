import bpy, math, os
from mathutils import Vector

OUT = r"C:/Path/To/SANDBOX\renders\vagon"
GLB = r"C:/Path/To/SANDBOX\godot\assets\models\mannequin_175.glb"

scn = bpy.context.scene
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        scn.render.engine = eng
        break
    except TypeError:
        continue
print("ENGINE", scn.render.engine)
scn.view_settings.view_transform = "Standard"
scn.view_settings.look = "None"
scn.view_settings.exposure = 0.0
try:
    scn.eevee.taa_render_samples = 32
except Exception as e:
    print("samples", e)

# ---- world ----
w = bpy.data.worlds.new("ScaleWorld")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.10, 0.11, 0.14, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
scn.world = w

# ---- mannequins ----
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=GLB)
new = [o for o in bpy.data.objects if o not in before]
print("IMPORTED", [o.name for o in new])
man = [o for o in new if o.type == "MESH"][0]
for o in new:
    if o.type != "MESH":
        o.hide_render = True
man.location = (0.0, -2.2, 0.0)

man2 = man.copy()
man2.data = man.data.copy()
man2.name = "MannequinExt"
scn.collection.objects.link(man2)
man2.location = (-2.5, 8.6, 0.0)

# ---- ground ----
bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, -0.005))
gp = bpy.context.object
gm = bpy.data.materials.new("Ground")
gm.use_nodes = True
gb = next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
gb.inputs["Base Color"].default_value = (0.055, 0.06, 0.07, 1)
gb.inputs["Roughness"].default_value = 0.85
gp.data.materials.append(gm)

# ---- lights ----
sd = bpy.data.lights.new("Sun", "SUN")
sd.energy = 4.0
sd.angle = math.radians(8)
so = bpy.data.objects.new("Sun", sd)
scn.collection.objects.link(so)
so.rotation_euler = Vector((-0.5, 0.7, -1.0)).to_track_quat("-Z", "Y").to_euler()

for i, y in enumerate([-3.75, -2.15, 2.15, 3.75]):
    ld = bpy.data.lights.new("sl%d" % i, "AREA")
    ld.energy = 2500.0
    ld.size = 1.4
    ld.size_y = 0.3
    ld.color = (1.0, 0.94, 0.84)
    ob = bpy.data.objects.new("sl%d" % i, ld)
    scn.collection.objects.link(ob)
    ob.location = (0.0, y, 2.84)
    ob.rotation_euler = (math.pi, 0, 0)

cd = bpy.data.cameras.new("SC")
cam = bpy.data.objects.new("SC", cd)
scn.collection.objects.link(cam)
scn.camera = cam

# ================= 1) exterior elevation: car + 1.75 m person =================
man.hide_render = True
cd.type = "ORTHO"
cd.ortho_scale = 19.0
scn.render.resolution_x = 1600
scn.render.resolution_y = 620
cam.location = (-11.0, 1.0, 1.35)
cam.rotation_euler = Vector((1, 0, 0)).to_track_quat("-Z", "Y").to_euler()
scn.render.filepath = os.path.join(OUT, "scale2_elevation.png")
bpy.ops.render.render(write_still=True)

# ================= 2) interior eye level =================
man.hide_render = False
man2.hide_render = True
cd.type = "PERSP"
cd.lens = 24.0
scn.render.resolution_x = 1280
scn.render.resolution_y = 720
cam.location = (0.0, -4.55, 1.62)
d = (Vector((0.0, -1.2, 1.5)) - Vector(cam.location)).normalized()
cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
scn.render.filepath = os.path.join(OUT, "scale2_inside.png")
bpy.ops.render.render(write_still=True)

# ================= 3) interior orthographic elevation =================
cd.type = "ORTHO"
cd.ortho_scale = 3.85
scn.render.resolution_x = 720
scn.render.resolution_y = 1000
cam.location = (0.0, -4.95, 1.45)
cam.rotation_euler = Vector((0, 1, 0)).to_track_quat("-Z", "Y").to_euler()
scn.render.filepath = os.path.join(OUT, "scale2_ortho_inside.png")
bpy.ops.render.render(write_still=True)

print("DONE")
