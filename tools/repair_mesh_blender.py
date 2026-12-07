"""
General mesh repair/cleanup (runs inside Blender). No hardcoded project values.

Modes:
  gentle  - keep UVs/textures: remove loose parts, merge verts, recalc normals, fill small holes
  game    - gentle + optional decimate target
  print   - watertight/manifold: voxel remesh (destroys UVs), then recalc/fill

Args (after --):
  --input <mesh> --output <glb> [--mode gentle|game|print] [--target-tris N] [--voxel-size 0.01]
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


def import_mesh(path):
    ext = os.path.splitext(path)[1].lower()
    before = set(bpy.data.objects)
    if ext in ('.glb', '.gltf'):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == '.obj':
        bpy.ops.wm.obj_import(filepath=path)
    elif ext == '.fbx':
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == '.stl':
        bpy.ops.wm.stl_import(filepath=path)
    elif ext == '.ply':
        bpy.ops.wm.ply_import(filepath=path)
    else:
        bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before and o.type == 'MESH']


def join_meshes(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    return obj


def remove_loose_parts(obj, keep_largest=True):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.separate(type='LOOSE')
    bpy.ops.object.mode_set(mode='OBJECT')
    parts = [o for o in bpy.context.selected_objects if o.type == 'MESH']
    if not parts:
        parts = [obj]
    if keep_largest and len(parts) > 1:
        parts_sorted = sorted(parts, key=lambda o: len(o.data.polygons), reverse=True)
        keep = parts_sorted[0]
        for o in parts_sorted[1:]:
            bpy.data.objects.remove(o, do_unlink=True)
        return keep
    return obj


def basic_cleanup(obj, merge_dist=0.0001):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.merge_by_distance(threshold=merge_dist)
    bpy.ops.mesh.delete_loose()
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')


def fill_holes(obj, max_sides=64):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.fill_holes(sides=max_sides)
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')


def voxel_remesh(obj, voxel_size=0.01):
    mod = obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    mod.mode = 'VOXEL'
    mod.voxel_size = voxel_size
    mod.use_remove_disconnected = True
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def decimate(obj, target_tris):
    deps = bpy.context.evaluated_depsgraph_get()
    m = obj.evaluated_get(deps).to_mesh()
    cur = len(m.polygons)
    obj.evaluated_get(deps).to_mesh_clear()
    if cur <= target_tris or target_tris <= 0:
        return cur
    ratio = max(0.01, min(1.0, target_tris / float(cur)))
    mod = obj.modifiers.new(name="Decimate", type='DECIMATE')
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    m2 = obj.evaluated_get(deps).to_mesh()
    out = len(m2.polygons)
    obj.evaluated_get(deps).to_mesh_clear()
    return out


def tris(obj):
    deps = bpy.context.evaluated_depsgraph_get()
    m = obj.evaluated_get(deps).to_mesh()
    n = len(m.polygons)
    obj.evaluated_get(deps).to_mesh_clear()
    return n


def export_glb(path, obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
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
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--mode', choices=['gentle', 'game', 'print'], default='gentle')
    p.add_argument('--target-tris', type=int, default=0)
    p.add_argument('--voxel-size', type=float, default=0.01)
    p.add_argument('--keep-all-parts', action='store_true')
    args = p.parse_args(argv)

    clear_scene()
    objs = import_mesh(args.input)
    if not objs:
        raise SystemExit('no meshes imported')
    name = os.path.splitext(os.path.basename(args.output))[0]
    obj = join_meshes(objs, name)

    if args.mode == 'print':
        voxel_remesh(obj, args.voxel_size)
        basic_cleanup(obj, merge_dist=args.voxel_size / 2)
        fill_holes(obj)
        basic_cleanup(obj, merge_dist=args.voxel_size / 4)
    else:
        obj = remove_loose_parts(obj, keep_largest=not args.keep_all_parts)
        basic_cleanup(obj)
        fill_holes(obj)
        basic_cleanup(obj)
        if args.target_tris > 0:
            decimate(obj, args.target_tris)

    # final normals
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    export_glb(args.output, obj)
    print(f"REPAIRED mode={args.mode} tris={tris(obj)} out={args.output}")


if __name__ == '__main__':
    argv = sys.argv
    if '--' in argv:
        argv = argv[argv.index('--') + 1:]
    else:
        argv = []
    main(argv)
