import bpy, math, os
from mathutils import Vector
OUT = r"C:/Path/To/SANDBOX\renders\vagon"
scn = bpy.context.scene
scn.render.engine = "BLENDER_EEVEE"
scn.render.resolution_x = 1280; scn.render.resolution_y = 720
scn.eevee.taa_render_samples = 32
scn.eevee.use_bloom = True
scn.view_settings.exposure = 0.5
w = bpy.data.worlds.new("W"); w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.05,0.055,0.07,1)
w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
scn.world = w
cd = bpy.data.cameras.new("C"); cam = bpy.data.objects.new("C", cd)
scn.collection.objects.link(cam); scn.camera = cam
def look(loc, target, lens=24):
    cam.location = Vector(loc)
    d = (Vector(target) - Vector(loc)).normalized()
    cam.rotation_euler = d.to_track_quat("-Z","Y").to_euler()
    cd.lens = lens
# 3/4 view
look((6.5, -8.0, 6.0), (-3.0, 3.0, 1.0), 28)
scn.render.filepath = os.path.join(OUT, "subway_34.png"); bpy.ops.render.render(write_still=True)
# top
cd.type = "ORTHO"; cd.ortho_scale = 10.0
cam.location = (-3.0, 3.2, 9.0); cam.rotation_euler = (0,0,0)
scn.render.filepath = os.path.join(OUT, "subway_top.png"); bpy.ops.render.render(write_still=True)
print("DONE")
