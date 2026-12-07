"""Feature-preserving retopo for AI-generated GLBs.

Pipeline: cleanup -> (voxel remesh if non-manifold) -> QuadriFlow -> UVs -> scale/origin -> GLB.

Usage:
  blender -b --factory-startup --python tools/retopo_asset.py -- \
      --input blender/imports/TeapotHero_raw.glb \
      --output blender/imports/TeapotHero_retopo.glb \
      --blend blender/imports/TeapotHero_retopo.blend \
      --faces 60000 --voxel 0.0015 --size 1.0
"""

import argparse
import json
import os
import sys

import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in list(bpy.data.meshes):
        if block.users == 0:
            bpy.data.meshes.remove(block)


def import_meshes(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before and o.type == "MESH"]


def join_meshes(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    return obj


def tri_count(obj):
    return len(obj.data.polygons)


def non_manifold_counts(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.mesh.select_non_manifold()
    edges = sum(1 for e in obj.data.edges if e.select)
    verts = sum(1 for v in obj.data.vertices if v.select)
    bpy.ops.object.mode_set(mode="OBJECT")
    return edges, verts


def cleanup(obj, merge=1e-5):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=merge)
    bpy.ops.mesh.delete_loose()
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def voxel_remesh(obj, size):
    mod = obj.modifiers.new("VoxelRemesh", "REMESH")
    mod.mode = "VOXEL"
    mod.voxel_size = size
    mod.use_smooth_shade = True
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def quadriflow(obj, faces):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    try:
        bpy.ops.object.quadriflow_remesh(
            target_faces=faces,
            use_preserve_sharp=True,
            use_preserve_boundary=True,
        )
    except TypeError:
        bpy.ops.object.quadriflow_remesh(target_faces=faces)


def unwrap(obj):
    if obj.data.uv_layers:
        return False
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    try:
        bpy.ops.uv.smart_project(angle_limit=1.15192, island_margin=0.02)
    except TypeError:
        bpy.ops.uv.smart_project()
    bpy.ops.object.mode_set(mode="OBJECT")
    return True


def scale_and_origin(obj, size):
    # world bounds
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for corner in obj.bound_box:
        w = obj.matrix_world @ Vector(corner)
        for i in range(3):
            lo[i] = min(lo[i], w[i])
            hi[i] = max(hi[i], w[i])
    dims = hi - lo
    factor = size / max(dims)
    obj.scale = (obj.scale.x * factor, obj.scale.y * factor, obj.scale.z * factor)
    bpy.context.view_layer.update()
    # recompute bounds and move so base center is at origin
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for corner in obj.bound_box:
        w = obj.matrix_world @ Vector(corner)
        for i in range(3):
            lo[i] = min(lo[i], w[i])
            hi[i] = max(hi[i], w[i])
    center_xy = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2
    obj.location.x -= center_xy[0]
    obj.location.y -= center_xy[1]
    obj.location.z -= lo.z
    bpy.context.view_layer.update()


def export_glb(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(
        filepath=path,
        use_selection=True,
        export_format="GLB",
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
    )


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--blend", default=None)
    p.add_argument("--faces", type=int, default=60000)
    p.add_argument("--voxel", type=float, default=0.0015)
    p.add_argument("--size", type=float, default=1.0)
    p.add_argument("--no-voxel", action="store_true")
    args = p.parse_args(argv)

    clear_scene()
    objs = import_meshes(args.input)
    if not objs:
        raise SystemExit("no meshes")
    obj = join_meshes(objs, os.path.splitext(os.path.basename(args.output))[0])

    cleanup(obj)
    input_tris = tri_count(obj)
    nm_edges, nm_verts = non_manifold_counts(obj)
    print(f"INPUT tris={input_tris} nonmanifold_edges={nm_edges} nonmanifold_verts={nm_verts}")

    if not args.no_voxel:
        print(f"VOXEL {args.voxel}")
        voxel_remesh(obj, args.voxel)
        cleanup(obj, merge=max(args.voxel / 4, 1e-6))
        nm_edges, nm_verts = non_manifold_counts(obj)
        print(f"POST_VOXEL tris={tri_count(obj)} nonmanifold_edges={nm_edges} nonmanifold_verts={nm_verts}")

    print(f"QUADIFLOW -> {args.faces}")
    quadriflow(obj, args.faces)
    cleanup(obj, merge=1e-6)
    nm_edges, nm_verts = non_manifold_counts(obj)
    print(f"RETOPO tris={tri_count(obj)} nonmanifold_edges={nm_edges} nonmanifold_verts={nm_verts}")

    unwrap(obj)
    scale_and_origin(obj, args.size)
    cleanup(obj, merge=1e-6)

    if args.blend:
        os.makedirs(os.path.dirname(args.blend) or ".", exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=args.blend)
    export_glb(args.output, obj)

    summary = {
        "input": args.input,
        "output": args.output,
        "faces": args.faces,
        "voxel": None if args.no_voxel else args.voxel,
        "input_tris": input_tris,
        "output_tris": tri_count(obj),
        "nonmanifold_edges": nm_edges,
        "uvs": bool(obj.data.uv_layers),
        "size": args.size,
    }
    print("RETOPO_JSON " + json.dumps(summary))


if __name__ == "__main__":
    main()