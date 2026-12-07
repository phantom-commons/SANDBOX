import bpy, math, os
from mathutils import Vector

OUT = r"C:/Path/To/SANDBOX\renders\vagon"
scn = bpy.context.scene
scn.render.engine = "BLENDER_EEVEE"
scn.render.resolution_x = 1280
scn.render.resolution_y = 720
scn.eevee.taa_render_samples = 32
scn.view_settings.exposure = 0.0

w = bpy.data.worlds.new("W"); w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.025, 0.035, 1)
scn.world = w

for i, y in enumerate([-3.75, -2.15, 2.15, 3.75]):
    ld = bpy.data.lights.new("pl%d" % i, "AREA")
    ld.energy = 900.0; ld.size = 1.4; ld.size_y = 0.3
    ld.color = (1.0, 0.94, 0.84)
    ob = bpy.data.objects.new("pl%d" % i, ld)
    scn.collection.objects.link(ob)
    ob.location = (0.0, y, 2.82)
    ob.rotation_euler = (math.pi, 0, 0)

cd = bpy.data.cameras.new("C")
cam = bpy.data.objects.new("C", cd)
scn.collection.objects.link(cam)
scn.camera = cam
cd.angle = math.radians(75)
pos = Vector((1.0, -4.0, 2.15))
fwd = Vector((-0.3664, 0.9069, -0.2079)).normalized()
cam.location = pos
cam.rotation_euler = fwd.to_track_quat("-Z", "Y").to_euler()

scn.render.filepath = os.path.join(OUT, "blender_exact_cam.png")
bpy.ops.render.render(write_still=True)

# workbench object-colour pass to identify the surfaces
scn.render.engine = "BLENDER_WORKBENCH"
sh = scn.display.shading
sh.light = "FLAT"
sh.color_type = "OBJECT"
for i, o in enumerate([x for x in bpy.data.objects if x.type == "MESH"]):
    r = ((i * 37) % 255) / 255.0
    g = ((i * 91) % 255) / 255.0
    b = ((i * 53) % 255) / 255.0
    o.color = (r, g, b, 1.0)
    print("COLORMAP|%s|%.3f %.3f %.3f" % (o.name, r, g, b))
scn.render.filepath = os.path.join(OUT, "blender_ids.png")
bpy.ops.render.render(write_still=True)
print("DONE")
