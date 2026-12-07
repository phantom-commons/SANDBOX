import bpy, bmesh, mathutils
o = bpy.data.objects["OverheadRails"]
bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
seen=set(); parts=[]
for v in bm.verts:
    if v.index in seen: continue
    stack=[v]; seen.add(v.index); comp=[]
    while stack:
        cur=stack.pop(); comp.append(cur)
        for e in cur.link_edges:
            ov=e.other_vert(cur)
            if ov.index not in seen:
                seen.add(ov.index); stack.append(ov)
    mn=mathutils.Vector((1e9,1e9,1e9)); mx=mathutils.Vector((-1e9,-1e9,-1e9))
    for vv in comp:
        for i in range(3):
            mn[i]=min(mn[i],vv.co[i]); mx[i]=max(mx[i],vv.co[i])
    parts.append((len(comp),[round(c,3) for c in mn],[round(c,3) for c in mx]))
bm.free()
print("PARTS", len(parts))
for p in sorted(parts, key=lambda t:-t[0])[:15]:
    print("PART|n=%d|min=%s|max=%s" % p)
