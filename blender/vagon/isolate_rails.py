import bpy, math, os
from mathutils import Vector
OUT = r"C:/Path/To/SANDBOX\renders\vagon"
scn = bpy.context.scene
scn.render.engine = "BLENDER_EEVEE"; scn.render.resolution_x = 1280; scn.render.resolution_y = 720
scn.eevee.taa_render_samples = 8
w = bpy.data.worlds.new("W"); w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.15,0.15,0.15,1); scn.world = w
cd = bpy.data.cameras.new("C"); cam = bpy.data.objects.new("C", cd)
scn.collection.objects.link(cam); scn.camera = cam; cd.angle = math.radians(75)
pos = Vector((1.0, -4.0, 2.15)); fwd = Vector((-0.3664, 0.9069, -0.2079)).normalized()
cam.location = pos; cam.rotation_euler = fwd.to_track_quat("-Z","Y").to_euler()
# only rails visible
for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = (o.name != "OverheadRails")
scn.render.filepath = os.path.join(OUT, "only_rails.png"); bpy.ops.render.render(write_still=True)
# everything except rails
for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = (o.name == "OverheadRails")
scn.render.filepath = os.path.join(OUT, "no_rails_only.png"); bpy.ops.render.render(write_still=True)
print("DONE")
