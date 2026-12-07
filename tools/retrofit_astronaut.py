"""Re-UV and re-material the Space Explorer low-poly with clean procedural materials.

Stage assign: create a new UV map, assign region materials (helmet metal, visor,
backpack, plastic suit, orange accents), save a blend and export a test GLB.
No baking yet.
"""

import argparse
import os
import sys

import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in list(bpy.data.meshes):
        if block.users == 0:
            bpy.data.meshes.remove(block)


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    objs = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    if not objs:
        raise SystemExit("no mesh")
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = "SpaceExplorer_Retex"
    return obj


def new_uv(obj):
    # drop any previous UVs so the new unwrap is the only map
    for uv in list(obj.data.uv_layers):
        obj.data.uv_layers.remove(uv)
    uv = obj.data.uv_layers.new(name="UV_Retex")
    obj.data.uv_layers.active = uv
    obj.data.uv_layers.active_index = len(obj.data.uv_layers) - 1
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15192, island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")
    print("UV: new map created")


def make_material(name, base, metallic=0.0, roughness=0.5, clearcoat=0.0, bump=0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = clearcoat
    elif "Clearcoat" in bsdf.inputs:
        bsdf.inputs["Clearcoat"].default_value = clearcoat
    if bump > 0:
        tex = mat.node_tree.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = 180.0
        tex.inputs["Detail"].default_value = 4.0
        bump_node = mat.node_tree.nodes.new("ShaderNodeBump")
        bump_node.inputs["Strength"].default_value = bump
        mat.node_tree.links.new(tex.outputs["Fac"], bump_node.inputs["Height"])
        mat.node_tree.links.new(bump_node.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def fix_normals(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.mesh.fill_holes(sides=0)
    bpy.ops.object.mode_set(mode="OBJECT")


def assign_by_vertex_split(obj, mats):
    """Assign materials per vertex, then split edges at material boundaries.

    This avoids the classic low-poly failure where one large triangle spans
    the backpack/suit or visor/helmet boundary and gets one material for
    the whole triangle.
    """

    def label_point(x, y, z, ny, nz):
        # visor: front window of the helmet
        if 0.35 < z < 0.47 and ny > 0.60 and abs(x) < 0.10:
            return 2
        # backpack: back shell / lower back
        if -0.02 < z < 0.32 and y < -0.08 and abs(x) < 0.21:
            return 3
        # orange cap on top of the helmet
        if z > 0.46 and abs(x) < 0.08 and nz > 0.2:
            return 4
        # helmet metal
        if z > 0.32:
            return 1
        return 0

    me = obj.data
    labels = [0] * len(me.vertices)
    for i, v in enumerate(me.vertices):
        labels[i] = label_point(v.co.x, v.co.y, v.co.z, v.normal.y, v.normal.z)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    label_by_venum = {v.index: labels[v.index] for v in bm.verts}

    edges = []
    for e in bm.edges:
        if len(e.link_faces) == 2:
            a, b = e.verts
            if label_by_venum.get(a.index, 0) != label_by_venum.get(b.index, 0):
                edges.append(e)
    bmesh.ops.split_edges(bm, edges=edges)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    face_labels = [0] * len(bm.faces)
    for f in bm.faces:
        labs = [
            label_point(v.co.x, v.co.y, v.co.z, v.normal.y, v.normal.z)
            for v in f.verts
        ]
        face_labels[f.index] = max(set(labs), key=labs.count)

    bm.to_mesh(me)
    bm.free()
    me.update()
    for i, p in enumerate(me.polygons):
        p.material_index = face_labels[i]
    me.update()

    counts = {i: 0 for i in range(len(mats))}
    for i, p in enumerate(me.polygons):
        counts[p.material_index] += 1
    for i, mat in enumerate(mats):
        print(f"MAT {i} {mat.name}: {counts[i]} faces")


def assign(obj, mats):
    me = obj.data
    # bounds in local space
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)
    width = max(max_x - min_x, 1e-6)
    height = max(max_z - min_z, 1e-6)
    head_thr = min_z + 0.82 * height
    pack_lo = min_z + 0.50 * height
    pack_hi = head_thr
    print(f"BOUNDS x[{min_x:.3f},{max_x:.3f}] y[{min_y:.3f},{max_y:.3f}] z[{min_z:.3f},{max_z:.3f}] h={height:.3f} head_thr={head_thr:.3f}")

    indices = [0] * len(me.polygons)
    counts = {i: 0 for i in range(len(mats))}
    for i, p in enumerate(me.polygons):
        c = p.center
        n = p.normal
        # visor first (front of helmet)
        if (c.z > head_thr + 0.04 and c.z < head_thr + 0.15 and n.y > 0.75):
            indices[i] = 2
        # backpack back shell
        elif (pack_lo < c.z < pack_hi and n.y < -0.25 and abs(c.x) < 0.20):
            indices[i] = 3
        # orange helmet top/back stripe
        elif (c.z > head_thr + 0.13 and n.y < 0.25 and abs(c.x) < 0.12):
            indices[i] = 4
        # helmet metal
        elif c.z > head_thr:
            indices[i] = 1
        else:
            indices[i] = 0
        counts[indices[i]] += 1

    me.polygons.foreach_set("material_index", indices)
    me.update()
    for i, mat in enumerate(mats):
        print(f"MAT {i} {mat.name}: {counts[i]} faces")


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True)
    p.add_argument("--blend", required=True)
    p.add_argument("--export", default=None)
    args = p.parse_args(argv)

    clear_scene()
    obj = import_glb(args.input)
    fix_normals(obj)
    new_uv(obj)

    suit = make_material("Suit_Plastic", (0.72, 0.70, 0.65), metallic=0.0, roughness=0.42, clearcoat=0.15, bump=0.06)
    metal = make_material("Helmet_Metal", (0.48, 0.51, 0.56), metallic=1.0, roughness=0.18, clearcoat=0.5, bump=0.10)
    visor = make_material("Visor_Glossy", (0.002, 0.003, 0.005), metallic=0.0, roughness=0.02, clearcoat=1.0)
    pack = make_material("Backpack_Plastic", (0.10, 0.11, 0.12), metallic=0.0, roughness=0.52, bump=0.05)
    orange = make_material("Accent_Orange", (0.95, 0.28, 0.01), metallic=0.0, roughness=0.35, clearcoat=0.25, bump=0.03)

    obj.data.materials.clear()
    for m in (suit, metal, visor, pack, orange):
        obj.data.materials.append(m)

    assign_by_vertex_split(obj, [suit, metal, visor, pack, orange])

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    os.makedirs(os.path.dirname(args.blend) or ".", exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=args.blend)
    if args.export:
        os.makedirs(os.path.dirname(args.export) or ".", exist_ok=True)
        bpy.ops.export_scene.gltf(
            filepath=args.export,
            use_selection=True,
            export_format="GLB",
            export_apply=True,
            export_texcoords=True,
            export_normals=False,
            export_materials="EXPORT",
        )
        print("EXPORTED", args.export)


if __name__ == "__main__":
    main()