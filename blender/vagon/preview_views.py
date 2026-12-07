"""Render preview views of a wagon blend. Usage:
blender -b file.blend --python preview_views.py -- <outprefix>
"""
import bpy
import math
import os
import sys

argv = sys.argv
prefix = "preview"
if "--" in argv:
    extra = argv[argv.index("--") + 1:]
    if extra:
        prefix = extra[0]

OUT = r"C:/Path/To/SANDBOX\renders\vagon"
os.makedirs(OUT, exist_ok=True)

scn = bpy.context.scene
scn.render.engine = "BLENDER_EEVEE"
scn.render.resolution_x = 1280
scn.render.resolution_y = 720
scn.render.film_transparent = False
scn.eevee.taa_render_samples = 48
scn.eevee.use_bloom = True
scn.eevee.bloom_intensity = 0.02
scn.view_settings.look = "None"
scn.view_settings.exposure = 0.0

# dark tunnel-ish world
world = bpy.data.worlds.get("PreviewWorld") or bpy.data.worlds.new("PreviewWorld")
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.02, 0.025, 0.035, 1.0)
bg.inputs[1].default_value = 6.0
scn.world = world

# ceiling strip lights (preview only)
for i, y in enumerate([-4.2, -1.6, 1.6, 4.2]):
    ld = bpy.data.lights.new("prev_area_%d" % i, "AREA")
    ld.energy = 900.0
    ld.size = 1.4
    ld.size_y = 0.30
    ld.color = (1.0, 0.94, 0.84)
    ob = bpy.data.objects.new("prev_area_%d" % i, ld)
    scn.collection.objects.link(ob)
    ob.location = (0.0, y, 2.82)
    ob.rotation_euler = (math.pi, 0, 0)

cam_data = bpy.data.cameras.new("PrevCam")
cam = bpy.data.objects.new("PrevCam", cam_data)
scn.collection.objects.link(cam)
scn.camera = cam
cam_data.lens = 17
cam_data.clip_start = 0.05

VIEWS = {
    "aisle": ((0.0, -4.75, 1.62), (math.radians(90), 0, 0), 16),
    "aisle_back": ((0.0, 4.7, 1.62), (math.radians(90), 0, math.radians(180)), 16),
    "door": ((0.3, -2.8, 1.55), (math.radians(88), 0, math.radians(-6)), 20),
    "corner": ((1.05, -4.4, 2.2), (math.radians(78), 0, math.radians(30)), 18),
    "seat": ((0.62, -3.2, 1.15), (math.radians(84), 0, math.radians(-55)), 24),
}

for name, (loc, rot, lens) in VIEWS.items():
    cam.location = loc
    cam.rotation_euler = rot
    cam_data.lens = lens
    cam_data.type = "PERSP"
    scn.render.filepath = os.path.join(OUT, "%s_%s.png" % (prefix, name))
    bpy.ops.render.render(write_still=True)

# top-down plan (helps to check the layout)
cam_data.type = "ORTHO"
cam_data.ortho_scale = 15.0
cam.location = (0.0, 0.0, 9.0)
cam.rotation_euler = (0.0, 0.0, 0.0)
scn.render.filepath = os.path.join(OUT, "%s_plan.png" % prefix)
bpy.ops.render.render(write_still=True)
print("PREVIEW_DONE")
