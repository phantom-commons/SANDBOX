import bpy, mathutils
for name in ["OverheadRails", "CeilingTrim", "CeilingLamps", "WindowFrames"]:
    o = bpy.data.objects.get(name)
    if not o:
        print("MISSING", name); continue
    mn = mathutils.Vector((1e9,1e9,1e9)); mx = mathutils.Vector((-1e9,-1e9,-1e9))
    for c in o.bound_box:
        w = o.matrix_world @ mathutils.Vector(c)
        for i in range(3):
            mn[i] = min(mn[i], w[i]); mx[i] = max(mx[i], w[i])
    print("OBJ|%s|verts=%d|tris=%d|min=%s|max=%s|mods=%s" % (name, len(o.data.vertices), len(o.data.loop_triangles), [round(v,2) for v in mn], [round(v,2) for v in mx], [m.type for m in o.modifiers]))
