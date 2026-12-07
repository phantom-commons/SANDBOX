"""
General-purpose LOD generator (runs inside Blender).
No hardcoded project values. Produces decimated GLB copies.

Args (after --):
  --input <glb> --outdir <dir> --name <BaseName> --levels "12000,6000,2000,500"
"""
import argparse
import os
import sys

import bpy


def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before and o.type == 'MESH']


def total_tris(objs):
    n = 0
    for o in objs:
        m = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        n += len(m.polygons)
        o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh_clear()
    return n


def decimate_to(obj, target):
    # approximate ratio based on current tris
    deps = bpy.context.evaluated_depsgraph_get()
    m = obj.evaluated_get(deps).to_mesh()
    cur = len(m.polygons)
    obj.evaluated_get(deps).to_mesh_clear()
    if cur <= target or target <= 0:
        return cur
    ratio = max(0.01, min(1.0, target / float(cur)))
    mod = obj.modifiers.new(name="LOD_Decimate", type='DECIMATE')
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    m2 = obj.evaluated_get(deps).to_mesh()
    out = len(m2.polygons)
    obj.evaluated_get(deps).to_mesh_clear()
    return out


def export_glb(path, objects):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=path,
        use_selection=True,
        export_format='GLB',
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials='EXPORT',
    )


def main(argv):
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True)
    p.add_argument("--outdir", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--levels", default="12000,6000,2000")  # comma-separated tri targets
    args = p.parse_args(argv)

    levels = [int(x.strip()) for x in args.levels.split(",") if x.strip()]
    if not levels:
        raise SystemExit("no LOD levels provided")

    os.makedirs(args.outdir, exist_ok=True)
    manifest = {"input": args.input, "name": args.name, "lods": []}

    for i, target in enumerate(levels):
        clear_scene()
        objs = import_glb(args.input)
        if not objs:
            raise SystemExit(f"no meshes imported from {args.input}")
        # decimate each mesh (skip collision proxies named *-col)
        for o in objs:
            if o.name.lower().endswith("-col") or o.name.lower().endswith("_col"):
                continue
            decimate_to(o, target)
        out_name = f"{args.name}_LOD{i}.glb"
        out_path = os.path.join(args.outdir, out_name)
        export_glb(out_path, objs)
        tris = total_tris([o for o in objs if not o.name.lower().endswith("-col") and not o.name.lower().endswith("_col")])
        manifest["lods"].append({"level": i, "target_tris": target, "tris": tris, "file": out_path})
        print(f"LOD{i}: target={target} tris={tris} -> {out_path}")

    manifest_path = os.path.join(args.outdir, f"{args.name}_lods.json")
    import json
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print("MANIFEST " + manifest_path)


if __name__ == "__main__":
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    main(argv)
