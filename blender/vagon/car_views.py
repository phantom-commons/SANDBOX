import bpy, math, os
from mathutils import Vector
OUT = r"C:/Path/To/SANDBOX\renders\station"
scn = bpy.context.scene
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        scn.render.engine = eng; break
    except TypeError: pass
scn.view_settings.view_transform = "Standard"
scn.render.resolution_x = 1000; scn.render.resolution_y = 620
w = bpy.data.worlds.new("W"); w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.25, 0.27, 0.30, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
scn.world = w
for i,(loc,en) in enumerate([((-8,-8,9), 900), ((8,8,9), 900), ((0,-14,6), 700)]):
    ld = bpy.data.lights.new("l%d"%i, "AREA"); ld.energy = en; ld.size = 6
    ob = bpy.data.objects.new("l%d"%i, ld); scn.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector((0,0,1.2))-Vector(loc)).normalized().to_track_quat("-Z","Y").to_euler()
cd = bpy.data.cameras.new("C"); cam = bpy.data.objects.new("C", cd)
scn.collection.objects.link(cam); scn.camera = cam
def shot(name, loc, tgt, lens=28):
    cd.lens = lens
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt)-Vector(loc)).normalized().to_track_quat("-Z","Y").to_euler()
    scn.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)
shot("car_side.png", (9, 0, 1.4), (0, 0, 1.2), 30)
shot("car_end.png", (0, -16, 1.5), (0, -6, 1.2), 40)
shot("car_34.png", (7, -11, 3.2), (0, 0, 1.1), 32)
print("DONE")
