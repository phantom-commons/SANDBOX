import bpy, bmesh
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=r"C:/Path/To/SANDBOX\godot\assets\models\mannequin_175.glb")
for o in bpy.data.objects:
    if o.type != "MESH":
        continue
    me = o.data
    print("OBJ", o.name, "verts", len(me.vertices), "polys", len(me.polygons), "mats", [m.name if m else None for m in me.materials])
    bm = bmesh.new(); bm.from_mesh(me)
    bm.normal_update()
    # count faces whose normal points toward mesh centroid (rough inward test)
    import mathutils
    c = sum((v.co for v in bm.verts), mathutils.Vector()) / max(len(bm.verts),1)
    inward = 0
    for f in bm.faces:
        if f.normal.dot(f.calc_center_median() - c) < -1e-4:
            inward += 1
    print("   inward_faces", inward, "of", len(bm.faces))
    bm.free()
