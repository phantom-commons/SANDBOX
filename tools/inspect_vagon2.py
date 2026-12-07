import bpy

print("IMAGES:")
for im in bpy.data.images:
    print("IMG|%s|filepath=%s|size=%s|packed=%s" % (im.name, im.filepath, tuple(im.size), bool(im.packed_file)))

print("UVS:")
for o in bpy.data.objects:
    if o.type == 'MESH':
        print("UV|%s|%s" % (o.name, [uv.name for uv in o.data.uv_layers]))

m = bpy.data.materials.get("Pared VAgon")
if m and m.use_nodes:
    print("NODES Pared VAgon:")
    for n in m.node_tree.nodes:
        extra = ""
        if n.type == 'TEX_IMAGE':
            extra = " image=%s" % (n.image.name if n.image else "None")
        if n.type == 'BSDF_PRINCIPLED':
            extra = " base=%s" % (tuple(round(v,3) for v in n.inputs['Base Color'].default_value),)
        print("  N|%s|%s%s|loc=%s" % (n.name, n.type, extra, tuple(round(v,1) for v in n.location)))

# scale/orientation check: which axis is "up" in the wagon
print("SCENE_ROT", bpy.context.scene.unit_settings.system)
print("SEL_MODE", bpy.context.mode)
