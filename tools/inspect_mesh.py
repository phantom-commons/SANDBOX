"""Inspect GLB topology: non-manifold edges/verts, boundary edges, zero-area faces, islands."""

import sys
from collections import defaultdict

import bmesh
import bpy


def import_glb(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        raise SystemExit("no mesh")
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    return bpy.context.view_layer.objects.active


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    path = argv[0]
    obj = import_glb(path)
    me = obj.data

    edge_faces = defaultdict(int)
    for p in me.polygons:
        vs = list(p.vertices)
        n = len(vs)
        for i in range(n):
            a, b = vs[i], vs[(i + 1) % n]
            edge_faces[(min(a, b), max(a, b))] += 1
    counts = defaultdict(int)
    for c in edge_faces.values():
        counts[c] += 1
    nonmanifold = sum(v for k, v in counts.items() if k != 2)
    boundary = counts.get(1, 0)
    zero_area = sum(1 for p in me.polygons if p.area < 1e-12)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    visited = set()
    islands = 0
    vols = []
    for v in bm.verts:
        if v.index in visited:
            continue
        islands += 1
        stack = [v]
        visited.add(v.index)
        fverts = set()
        while stack:
            x = stack.pop()
            fverts.add(x.index)
            for e in x.link_edges:
                o = e.other_vert(x)
                if o.index not in visited:
                    visited.add(o.index)
                    stack.append(o)
        # make a temp bmesh of this island to compute signed volume
        sub = bmesh.new()
        vmap = {}
        for vi in sorted(fverts):
            vmap[vi] = sub.verts.new(bm.verts[vi].co)
        sub.verts.ensure_lookup_table()
        for f in bm.faces:
            if all(v.index in fverts for v in f.verts):
                try:
                    nf = sub.faces.new([vmap[v.index] for v in f.verts])
                except ValueError:
                    pass
        try:
            vol = sub.calc_volume(signed=True)
        except Exception:
            vol = 0.0
        vols.append(vol)
        sub.free()

    print("ISSUBE" + " " * 100)
    print(f"tris={len(me.polygons)} verts={len(me.vertices)}")
    print(f"edges_total={len(edge_faces)} nonmanifold_edges={nonmanifold} boundary_edges={boundary}")
    print(f"edge_face_counts={dict(sorted(counts.items()))}")
    print(f"zero_area_faces={zero_area} islands={islands} negative_volume_islands={sum(1 for v in vols if v < 0)}")
    print(f"total_volume={sum(vols):.6f}")


if __name__ == "__main__":
    main()