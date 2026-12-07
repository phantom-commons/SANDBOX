import bpy, mathutils
dg = bpy.context.evaluated_depsgraph_get()
def bbox_eval(objs):
    mn = mathutils.Vector((1e9,1e9,1e9)); mx = mathutils.Vector((-1e9,-1e9,-1e9))
    for o in objs:
        if o.type != "MESH": continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        for v in me.vertices:
            w = ev.matrix_world @ v.co
            for i in range(3):
                mn[i] = min(mn[i], w[i]); mx[i] = max(mx[i], w[i])
        ev.to_mesh_clear()
    return mn, mx
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
mn, mx = bbox_eval(meshes)
print("EVAL_BBOX min=%s max=%s size=%s" % ([round(v,3) for v in mn], [round(v,3) for v in mx], [round(mx[i]-mn[i],3) for i in range(3)]))
for o in meshes:
    if o.name in ("Shell","Techo.001","Suelo","Pared VAgon"):
        omn, omx = bbox_eval([o])
        print("OBJ|%s|z=%.3f..%.3f|y=%.3f..%.3f|x=%.3f..%.3f|scale=%s" % (o.name, omn[2], omx[2], omn[1], omx[1], omn[0], omx[0], [round(v,3) for v in o.scale]))
