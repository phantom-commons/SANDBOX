"""Voxel-remesh + decimate test for a raw AI-generated GLB.

Usage:
  blender -b --factory-startup --python tools/voxel_clean_test.py -- \
      --input blender/imports/TeapotHero_raw.glb \
      --out blender/imports/TeapotHero_vox.blend \
      --voxel 0.0015 --tris 60000
"""

import argparse
import sys

import bpy


def tri_count(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def decimate(obj, target):
    current = tri_count(obj)
    for _ in range(14):
        if current <= target:
            break
        step = max(target, int(current * 0.5))
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        mod = obj.modifiers.new("Dec", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = max(step / float(current), 0.001)
        mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=mod.name)
        current = tri_count(obj)
        print("DECIMATE", current, "target", target)


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--voxel", type=float, default=0.0015)
    p.add_argument("--tris", type=int, default=60000)
    args = p.parse_args(argv)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=args.input)
    obj = [o for o in bpy.data.objects if o.type == "MESH"][0]
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    print("START tris", tri_count(obj))

    mod = obj.modifiers.new("VoxelRemesh", "REMESH")
    mod.mode = "VOXEL"
    mod.voxel_size = args.voxel
    mod.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    print("VOXEL tris", tri_count(obj))

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-6)
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    decimate(obj, args.tris)
    bpy.ops.wm.save_as_mainfile(filepath=args.out)
    print("SAVED", args.out, "tris", tri_count(obj))


if __name__ == "__main__":
    main()