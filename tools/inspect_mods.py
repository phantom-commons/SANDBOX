import bpy
for o in bpy.data.objects:
    if o.type != 'MESH':
        continue
    mods = [(m.name, m.type) for m in o.modifiers]
    print("OBJ|%s|loc=%s|rot=%s|scale=%s|mods=%s|verts=%d" % (
        o.name, [round(v,2) for v in o.location], [round(v,2) for v in o.rotation_euler],
        [round(v,2) for v in o.scale], mods, len(o.data.vertices)))
