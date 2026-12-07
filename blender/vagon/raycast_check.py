import bpy
import math
from mathutils import Vector

scn = bpy.context.scene
cam_data = bpy.data.cameras.new("RC")
cam = bpy.data.objects.new("RC", cam_data)
scn.collection.objects.link(cam)
scn.camera = cam
cam_data.lens = 17
cam_data.angle = math.radians(75)

# Godot (x,y,z) -> Blender (x, -z, y)
pos = Vector((1.0, -4.0, 2.15))
fwd = Vector((-0.366, 0.908, -0.208)).normalized()
cam.location = pos
cam.rotation_euler = fwd.to_track_quat("-Z", "Y").to_euler()

depsgraph = bpy.context.evaluated_depsgraph_get()
right = fwd.cross(Vector((0, 0, 1))).normalized()
up = right.cross(fwd).normalized()

for name, u, v in [("center", 0.0, 0.0), ("upper_left", -0.55, 0.45),
                   ("upper_left2", -0.35, 0.30), ("upper_right", 0.5, 0.4),
                   ("ceiling", 0.0, 0.55)]:
    d = (fwd + right * u + up * v).normalized()
    hit, loc, nrm, idx, obj, mat = scn.ray_cast(depsgraph, pos, d)
    if hit:
        print("HIT|%s|%s|dist=%.2f|loc=%s|normal=%s" % (
            name, obj.name, (loc - pos).length,
            [round(c, 2) for c in loc], [round(c, 2) for c in nrm]))
    else:
        print("HIT|%s|none" % name)
