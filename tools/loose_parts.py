import bpy, bmesh, mathutils
from collections import defaultdict

def loose_parts(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.verts.ensure_lookup_table()
    seen = set()
    parts = []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack = [v]
        seen.add(v.index)
        comp = []
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in seen:
                    seen.add(ov.index)
                    stack.append(ov)
        parts.append(comp)
    out = []
    for comp in parts:
        mn = mathutils.Vector((1e9, 1e9, 1e9)); mx = mathutils.Vector((-1e9, -1e9, -1e9))
        for v in comp:
            w = o.matrix_world @ v.co
            for i in range(3):
                mn[i] = min(mn[i], w[i]); mx[i] = max(mx[i], w[i])
        out.append((len(comp), [round(x, 2) for x in mn], [round(x, 2) for x in mx]))
    bm.free()
    return out

for name in ["Asiientos", "Agarraderas asientos", "Pasamanos base.001", "Pared cabina", "Vagon", "Crow Molding"]:
    o = bpy.data.objects.get(name)
    if not o:
        continue
    parts = loose_parts(o)
    print("PART|%s|count=%d" % (name, len(parts)))
    for p in sorted(parts, key=lambda t: -t[0])[:24]:
        print("   ", p)
