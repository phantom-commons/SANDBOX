import bpy, mathutils
def bbox(objs):
    mn = mathutils.Vector((1e9,1e9,1e9)); mx = mathutils.Vector((-1e9,-1e9,-1e9))
    for o in objs:
        if o.type != "MESH": continue
        for c in o.bound_box:
            w = o.matrix_world @ mathutils.Vector(c)
            for i in range(3):
                mn[i] = min(mn[i], w[i]); mx[i] = max(mx[i], w[i])
    return mn, mx
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
tris = 0
for o in meshes:
    o.data.calc_loop_triangles(); tris += len(o.data.loop_triangles)
print("TRIS", tris, "MESHES", len(meshes))
mn, mx = bbox(meshes)
print("BBOX", [round(v,2) for v in mn], [round(v,2) for v in mx], "SIZE", [round(mx[i]-mn[i],2) for i in range(3)])
for o in meshes:
    o.data.calc_loop_triangles()
    print("OBJ|%s|tris=%d|verts=%d|loc=%s|rot=%s|scale=%s|mods=%s|mats=%s" % (
        o.name, len(o.data.loop_triangles), len(o.data.vertices),
        [round(v,2) for v in o.location], [round(v,2) for v in o.rotation_euler],
        [round(v,2) for v in o.scale], [(m.name, m.type) for m in o.modifiers],
        [m.name if m else None for m in o.data.materials]))
for o in bpy.data.objects:
    if o.type in ("LIGHT","CAMERA"):
        print("EXTRA|%s|%s|loc=%s|rot=%s" % (o.name, o.type, [round(v,2) for v in o.location], [round(v,2) for v in o.rotation_euler]))
