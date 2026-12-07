import bpy, mathutils
mn = mathutils.Vector((1e9,1e9,1e9)); mx = mathutils.Vector((-1e9,-1e9,-1e9))
n = 0
for o in bpy.data.objects:
    if o.type != "MESH": continue
    n += 1
    for c in o.bound_box:
        w = o.matrix_world @ mathutils.Vector(c)
        for i in range(3):
            mn[i] = min(mn[i], w[i]); mx[i] = max(mx[i], w[i])
print("VAGON_BBOX size=%s min=%s max=%s meshes=%d" % ([round(mx[i]-mn[i],3) for i in range(3)], [round(v,3) for v in mn], [round(v,3) for v in mx], n))
