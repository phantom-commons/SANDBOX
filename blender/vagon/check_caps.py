import bpy
from mathutils import Vector
for name in ("Shell", "EndWalls"):
    o = bpy.data.objects.get(name)
    if not o:
        print("MISSING", name); continue
    me = o.data
    caps = []
    for p in me.polygons:
        n = p.normal
        c = p.center
        if abs(n.y) > 0.85 and abs(c.y) > 4.5:
            caps.append((round(c.y, 2), round(n.y, 2), round(p.area, 3)))
    print("OBJ|%s|polys=%d|ycap_faces=%d" % (name, len(me.polygons), len(caps)))
    ys = sorted(set(round(c[0], 1) for c in caps))
    print("   cap y values:", ys[:20])
    print("   total cap area:", round(sum(c[2] for c in caps), 3))
    # any face at the very ends?
    for target in (-7.5, 7.5, -5.0, 5.0):
        sel = [p for p in me.polygons if abs(p.center.y - target) < 0.06 and abs(p.normal.y) > 0.7]
        print("   near y=%.1f: %d faces, area %.3f" % (target, len(sel), sum(p.area for p in sel)))
