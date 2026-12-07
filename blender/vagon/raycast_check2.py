import bpy, math
from mathutils import Vector
scn = bpy.context.scene
cam_data = bpy.data.cameras.new("RC"); cam = bpy.data.objects.new("RC", cam_data)
scn.collection.objects.link(cam); scn.camera = cam; cam_data.angle = math.radians(75)
pos = Vector((1.0, -4.0, 2.15)); fwd = Vector((-0.366, 0.908, -0.208)).normalized()
right = fwd.cross(Vector((0,0,1))).normalized(); up = right.cross(fwd).normalized()
dg = bpy.context.evaluated_depsgraph_get()
for name, u, v in [("ul", -0.55, 0.45), ("ul2", -0.35, 0.30), ("ur", 0.5, 0.4)]:
    d = (fwd + right*u + up*v).normalized()
    hit, loc, nrm, idx, obj, mat = scn.ray_cast(dg, pos, d)
    if hit:
        me = obj.data
        mi = me.polygons[idx].material_index if idx < len(me.polygons) else -1
        mname = me.materials[mi].name if 0 <= mi < len(me.materials) else "?"
        print("HIT|%s|obj=%s|mat=%s|mi=%d|smooth=%s" % (name, obj.name, mname, mi, me.polygons[idx].use_smooth))
sh = bpy.data.objects["Shell"]
print("SHELL_SLOTS", [m.name if m else None for m in sh.data.materials])
from collections import Counter
print("SHELL_FACES", Counter(p.material_index for p in sh.data.polygons))
