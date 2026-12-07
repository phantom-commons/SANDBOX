import bpy, mathutils
for o in sorted(bpy.data.objects, key=lambda x: x.name):
    if o.type != "MESH": continue
    mnx = 1e9; mxx = -1e9
    for c in o.bound_box:
        w = o.matrix_world @ mathutils.Vector(c)
        mnx = min(mnx, w.x); mxx = max(mxx, w.x)
    if mxx > 1.35 or mnx < -1.35:
        print("WIDE|%s|x=%.3f..%.3f" % (o.name, mnx, mxx))
