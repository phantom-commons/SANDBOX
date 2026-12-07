import bpy, mathutils, json

def bbox(objs):
    mn = mathutils.Vector((1e9, 1e9, 1e9))
    mx = mathutils.Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type != 'MESH':
            continue
        for c in o.bound_box:
            w = o.matrix_world @ mathutils.Vector(c)
            for i in range(3):
                mn[i] = min(mn[i], w[i]); mx[i] = max(mx[i], w[i])
    return mn, mx

scn = bpy.context.scene
print("SCENE_UNIT", scn.unit_settings.system, scn.unit_settings.scale_length)
print("ENGINE", scn.render.engine)

meshes = [o for o in bpy.data.objects if o.type == 'MESH']
total_tris = 0
for o in meshes:
    me = o.data
    me.calc_loop_triangles()
    total_tris += len(me.loop_triangles)
print("MESH_OBJECTS", len(meshes), "TOTAL_TRIS", total_tris)

mn, mx = bbox(meshes)
print("BBOX_MIN", [round(v, 3) for v in mn])
print("BBOX_MAX", [round(v, 3) for v in mx])
print("SIZE", [round(mx[i] - mn[i], 3) for i in range(3)])

for o in bpy.data.objects:
    if o.type == 'MESH':
        me = o.data
        me.calc_loop_triangles()
        mats = [m.name if m else "None" for m in me.materials]
        o_mn, o_mx = bbox([o])
        print("OBJ|%s|tris=%d|verts=%d|mats=%s|min=%s|max=%s|parent=%s" % (
            o.name, len(me.loop_triangles), len(me.vertices), ",".join(mats),
            [round(v, 2) for v in o_mn], [round(v, 2) for v in o_mx],
            o.parent.name if o.parent else "-"))

for m in bpy.data.materials:
    info = []
    if m.use_nodes:
        for n in m.node_tree.nodes:
            info.append(n.type)
    print("MAT|%s|nodes=%s|blend=%s" % (m.name, ",".join(sorted(set(info))), m.blend_method))

for o in bpy.data.objects:
    if o.type == 'LIGHT':
        print("LIGHT|%s|%s|energy=%s" % (o.name, o.data.type, o.data.energy))
    if o.type == 'CAMERA':
        print("CAM|%s|loc=%s|rot=%s" % (o.name, [round(v, 2) for v in o.location], [round(v, 2) for v in o.rotation_euler]))
