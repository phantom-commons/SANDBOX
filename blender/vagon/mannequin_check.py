import bpy, math, os
from mathutils import Vector
OUT = r"C:/Path/To/SANDBOX\renders\godot"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=r"C:/Path/To/SANDBOX\godot\assets\models\mannequin_175.glb")
ob = [o for o in bpy.data.objects if o.type == "MESH"][0]
print("MATS", [m.name if m else None for m in ob.data.materials])
idx = {}
for p in ob.data.polygons:
    idx[p.material_index] = idx.get(p.material_index, 0) + 1
print("MATIDX", idx)
# normals: count faces pointing away from local body axis per z-band
import bmesh
bm = bmesh.new(); bm.from_mesh(ob.data); bm.normal_update()
bad = 0
for f in bm.faces:
    c = f.calc_center_median()
    # torso band only
    if 0.98 < c.z < 1.42:
        # outward in xy from axis
        radial = Vector((c.x, c.y, 0))
        if radial.length > 1e-4 and f.normal.dot(radial.normalized()) < -0.5:
            bad += 1
print("TORSO_INWARD", bad)
bm.free()
scn = bpy.context.scene
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        scn.render.engine = eng; break
    except TypeError: pass
scn.view_settings.view_transform = "Standard"
scn.render.resolution_x = 500; scn.render.resolution_y = 700
w = bpy.data.worlds.new("W"); w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.3,0.32,0.35,1)
w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
scn.world = w
ld = bpy.data.lights.new("L","AREA"); ld.energy=300; ld.size=3
lo = bpy.data.objects.new("L", ld); scn.collection.objects.link(lo)
lo.location=(2,-3,3); lo.rotation_euler=(Vector((0,0,1))-Vector((2,-3,3))).normalized().to_track_quat("-Z","Y").to_euler()
cd = bpy.data.cameras.new("C"); cam = bpy.data.objects.new("C",cd)
scn.collection.objects.link(cam); scn.camera=cam; cd.lens=50
for name, loc in (("mq_front",(0,-4,1.1)),("mq_back",(0,4,1.1)),("mq_side",(4,0,1.1))):
    cam.location=Vector(loc)
    cam.rotation_euler=(Vector((0,0,0.95))-Vector(loc)).normalized().to_track_quat("-Z","Y").to_euler()
    scn.render.filepath=os.path.join(OUT,name+".png")
    bpy.ops.render.render(write_still=True)
print("DONE")
