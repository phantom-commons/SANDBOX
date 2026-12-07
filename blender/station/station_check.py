import bpy
import math
import os
from mathutils import Vector

OUT = r"C:/Path/To/SANDBOX\renders\station"
GLB = r"C:/Path/To/SANDBOX\godot\assets\models\station_platform.glb"
os.makedirs(OUT, exist_ok=True)

scn = bpy.context.scene
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        scn.render.engine = eng
        break
    except TypeError:
        continue
scn.view_settings.view_transform = "Standard"
scn.render.resolution_x = 1280
scn.render.resolution_y = 720
try:
    scn.eevee.taa_render_samples = 48
except Exception:
    pass
try:
    scn.eevee.use_bloom = True
except Exception:
    pass

w = bpy.data.worlds.new("SW")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.045, 0.05, 0.06, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.35
scn.world = w

bpy.ops.import_scene.gltf(filepath=GLB)
print("IMPORTED_STATION")

# platform light strips as actual lights
for i, y in enumerate([-30, -18, -6, 6, 18, 30]):
    ld = bpy.data.lights.new("pl%d" % i, "AREA")
    ld.energy = 1600.0
    ld.size = 0.5
    ld.size_y = 5.0
    ld.color = (1.0, 0.96, 0.88)
    ob = bpy.data.objects.new("pl%d" % i, ld)
    scn.collection.objects.link(ob)
    ob.location = (2.75, y, 3.62)
    ob.rotation_euler = (0, 0, 0)

cd = bpy.data.cameras.new("C")
cam = bpy.data.objects.new("C", cd)
scn.collection.objects.link(cam)
scn.camera = cam
cd.lens = 22.0


def look(loc, target, lens=22.0):
    cd.lens = lens
    cam.location = Vector(loc)
    d = (Vector(target) - Vector(loc)).normalized()
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


# 1) standing in the aisle, looking out the right-hand window
look((0.0, -3.0, 1.42), (3.4, -3.0, 1.15), 20.0)
scn.render.filepath = os.path.join(OUT, "out_window.png")
bpy.ops.render.render(write_still=True)

# 2) standing in the aisle looking out at a shallower angle
look((0.0, -2.2, 1.45), (2.6, -5.4, 1.25), 22.0)
scn.render.filepath = os.path.join(OUT, "out_window_angle.png")
bpy.ops.render.render(write_still=True)

# 3) from the platform, looking along it at the train
look((4.3, -14.0, 1.65), (1.0, 2.0, 1.1), 26.0)
scn.render.filepath = os.path.join(OUT, "platform_train.png")
bpy.ops.render.render(write_still=True)

print("DONE")
