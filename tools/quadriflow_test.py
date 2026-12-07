"""Quick Quadriflow remesh test on a raw GLB.

Usage:
  blender -b --factory-startup --python tools/quadriflow_test.py -- \
      --input blender/imports/TeapotHero_raw.glb --out blender/imports/TeapotHero_quad.blend \
      --faces 60000
"""

import argparse
import os
import sys

import bpy


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--faces", type=int, default=60000)
    args = p.parse_args(argv)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=args.input)
    objs = [o for o in bpy.data.objects if o.type == "MESH"]
    if not objs:
        raise SystemExit("no meshes")
    obj = objs[0]
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    print(f"QUADFLOW start {obj.name} tris={len(obj.data.polygons)}")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-5)
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.mesh.select_non_manifold()
    print("NONMANIFEST_EDGES", sum(1 for e in obj.data.edges if e.select))
    bpy.ops.mesh.select_all(action="SELECT")
    try:
        bpy.ops.mesh.fill_holes(sides=0)
    except Exception as exc:
        print("FILL_HOLES_FAIL", exc)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.mesh.select_non_manifold()
    print("NONMANIFEST_AFTER", sum(1 for e in obj.data.edges if e.select))
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.quadriflow_remesh(target_faces=args.faces)
    print("QUADFLOW done", obj.data.name, "polys", len(obj.data.polygons))
    bpy.ops.wm.save_as_mainfile(filepath=args.out)


if __name__ == "__main__":
    main()