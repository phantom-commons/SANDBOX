import bpy
print("SCENES", [s.name for s in bpy.data.scenes])
print("OBJCOUNT", len(bpy.data.objects))
print("OBJECTS", ", ".join(o.name for o in bpy.data.objects)[:600])
for m in bpy.data.materials:
    if not m.use_nodes:
        continue
    for n in m.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            c = n.inputs["Base Color"].default_value
            print("MAT|%s|base=(%.2f, %.2f, %.2f)" % (m.name, c[0], c[1], c[2]))
