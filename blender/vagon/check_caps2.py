import bpy
for name in ("Shell", "EndWalls"):
    o = bpy.data.objects.get(name)
    me = o.data
    mw = o.matrix_world
    print("OBJ|%s|loc=%s|polys=%d" % (name, [round(v,2) for v in o.location], len(me.polygons)))
    for target in (-7.5, -5.0, 5.0, 7.5):
        area = 0.0; cnt = 0
        for p in me.polygons:
            c = mw @ p.center
            n = (mw.to_3x3() @ p.normal).normalized()
            if abs(c.y - target) < 0.08 and abs(n.y) > 0.7:
                area += p.area; cnt += 1
        print("   y=%.1f -> %d faces, area %.3f" % (target, cnt, area))
