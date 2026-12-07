"""Repair a GLB: fill boundary/non-manifold holes, fix per-island normals, keep all parts.

Usage:
  blender -b --factory-startup --python tools/repair_mesh_clean.py -- \
      --input in.glb --output out.glb [--blend out.blend]
"""

import argparse
import os
import sys

import bmesh
import bpy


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


def edit_mode(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if bpy.context.object and bpy.context.object.mode != "EDIT":
        bpy.ops.object.mode_set(mode="EDIT")


def object_mode(obj):
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")


def basic_cleanup(obj, merge=1e-5):
    edit_mode(obj)
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=merge)
    bpy.ops.mesh.delete_loose()
    bpy.ops.mesh.normals_make_consistent(inside=False)
    object_mode(obj)


def fill_holes(obj, sides=64):
    edit_mode(obj)
    bpy.ops.mesh.select_all(action="SELECT")
    try:
        bpy.ops.mesh.fill_holes(sides=sides)
    except TypeError:
        bpy.ops.mesh.fill_holes()
    bpy.ops.mesh.normals_make_consistent(inside=False)
    object_mode(obj)


def counts(obj):
    edit_mode(obj)
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.mesh.select_non_manifold()
    edges = sum(1 for e in obj.data.edges if e.select)
    verts = sum(1 for v in obj.data.vertices if v.select)
    object_mode(obj)
    return edges, verts


def fix_island_normals(obj):
    """Recalc outward per connected component; reverse negative-volume islands."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    visited = set()
    islands = []
    for v in bm.verts:
        if v.index in visited:
            continue
        stack = [v]
        visited.add(v.index)
        faces = set()
        while stack:
            x = stack.pop()
            for f in x.link_faces:
                if f not in faces:
                    faces.add(f)
                    for y in f.verts:
                        if y.index not in visited:
                            visited.add(y.index)
                            stack.append(y)
        islands.append(faces)

    for faces in islands:
        bmesh.ops.recalc_face_normals(bm, faces=list(faces))

    reversed_count = 0
    for faces in islands:
        vol = 0.0
        for f in faces:
            vs = [v.co.copy() for v in f.verts]
            n = len(vs)
            for i in range(1, n - 1):
                vol += vs[0].dot(vs[i].cross(vs[i + 1])) / 6.0
        if vol < 0:
            bmesh.ops.reverse_faces(bm, faces=list(faces))
            reversed_count += 1

    bm.to_mesh(me)
    bm.free()
    me.update()
    return len(islands), reversed_count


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
    p.add_argument("--no-fill", action="store_true")
    p.add_argument("--fix-normals", action="store_true")
    args = p.parse_args(argv)

    clear_scene()
    objs = import_meshes(args.input)
    if not objs:
        raise SystemExit("no meshes")
    obj = join_meshes(objs, os.path.splitext(os.path.basename(args.output))[0])

    basic_cleanup(obj)
    if not args.no_fill:
        fill_holes(obj)
        basic_cleanup(obj, merge=1e-6)
    nm_edges, nm_verts = counts(obj)
    print(f"AFTER_FILL tris={len(obj.data.polygons)} nonmanifold_edges={nm_edges} nonmanifold_verts={nm_verts}")

    if args.fix_normals:
        islands, reversed_count = fix_island_normals(obj)
    else:
        islands, reversed_count = -1, -1
    print(f"AFTER_NORMALS islands={islands} reversed={reversed_count} nonmanifold_edges={nm_edges} nonmanifold_verts={nm_verts}")

    if nm_edges > 0:
        raise SystemExit("still non-manifold after fill; refusing to retopo")

    if args.blend:
        os.makedirs(os.path.dirname(args.blend) or ".", exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=args.blend)
    export_glb(args.output, obj)
    print(f"REPAIRED tris={len(obj.data.polygons)} out={args.output}")


if __name__ == "__main__":
    main()