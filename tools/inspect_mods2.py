import bpy
for o in bpy.data.objects:
    if not o.modifiers:
        continue
    print("OBJ", o.name)
    for m in o.modifiers:
        d = {}
        for p in m.bl_rna.properties:
            if p.identifier in ("rna_type", "name", "type"):
                continue
            try:
                v = getattr(m, p.identifier)
                if hasattr(v, "name"):
                    v = "<" + v.name + ">"
                elif not isinstance(v, (int, float, str, bool)):
                    v = str(v)
                d[p.identifier] = v
            except Exception:
                pass
        print("   ", m.type, d)
