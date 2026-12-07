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
mn, mx = bbox(meshes)
print("VAGON_BBOX min=%s max=%s size=%s" % ([round(v,3) for v in mn], [round(v,3) for v in mx], [round(mx[i]-mn[i],3) for i in range(3)]))
print("MESHES", len(meshes))
for o in sorted(meshes, key=lambda x: x.name):
    omn, omx = bbox([o])
    print("OBJ|%s|z=%.3f..%.3f|y=%.3f..%.3f|x=%.3f..%.3f" % (o.name, omn[2], omx[2], omn[1], omx[1], omn[0], omx[0]))
