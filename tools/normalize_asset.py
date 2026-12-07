"""Normalize an imported mesh into the SANDBOX conventions.

The gap between a raw mesh (AI-generated, MagicaVoxel export, etc.) and this
project's pipeline is always the same: wrong scale, arbitrary origin, too many
triangles, no collision proxy, no root empty, no collection. This script closes
that gap so an asset becomes indistinguishable from a hand-built one downstream.

Input formats: .glb/.gltf/.obj/.ply/.fbx/.stl (Blender import operators).

Conventions enforced (see Vault/Welcome.md):
    - 1 Blender unit = 1 metre
    - origin at the base centre of the object
    - meshes ending in "-col" become Godot collision shapes
    - everything hangs off a "<Name>_Root" empty

Usage, headless:
    blender -b --factory-startup --python tools/normalize_asset.py -- \
        --input raw.glb --name Valve --size 1.2 --tris 15000

    # MagicaVoxel / other export:
    blender -b --factory-startup --python tools/normalize_asset.py -- \
        --input export/prop.obj --name VoxelProp --size 0.5 --tris 8000

Usage, live session (MCP execute_code):
    import sys; sys.path.append(r"...\\SANDBOX\\tools")
    from normalize_asset import normalize
    normalize(r"...\\raw.glb", name="Valve", size=1.2, tris=15000)

Writes:
    <SANDBOX>/blender/imports/<Name>.blend
    <SANDBOX>/godot/assets/models/<Name>.glb   (unless --out-dir / --no-export)

Prints one line:  NORMALIZE_JSON {...}
"""

import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

SANDBOX = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if not os.path.isdir(os.path.join(SANDBOX, "godot")):
    SANDBOX = r"C:/Path/To/SANDBOX"

GODOT_PROJECT = os.path.join(SANDBOX, "godot")
MODELS_DIR = os.path.join(GODOT_PROJECT, "assets", "models")
BLEND_DIR = os.path.join(SANDBOX, "blender", "imports")


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def tri_count(mesh):
    return sum(max(len(p.vertices) - 2, 0) for p in mesh.polygons)


def select_only(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def clear_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
        for item in list(block):
            if item.users == 0:
                block.remove(item)


def import_mesh_file(path):
    before = set(bpy.data.objects)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".obj":
        if hasattr(bpy.ops.wm, "obj_import"):
            bpy.ops.wm.obj_import(filepath=path)
        else:
            bpy.ops.import_scene.obj(filepath=path)
    elif ext == ".ply":
        if hasattr(bpy.ops.wm, "ply_import"):
            bpy.ops.wm.ply_import(filepath=path)
        else:
            bpy.ops.import_mesh.ply(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".stl":
        if hasattr(bpy.ops.wm, "stl_import"):
            bpy.ops.wm.stl_import(filepath=path)
        else:
            bpy.ops.import_mesh.stl(filepath=path)
    else:
        raise RuntimeError(f"Unsupported input format '{ext}': {path}")
    return [o for o in bpy.data.objects if o not in before]


def merge_meshes(objects):
    """Drop glTF hierarchy empties, keep world transforms, join into one mesh."""
    meshes = [o for o in objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("No mesh found in the imported file")

    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")

    for o in [o for o in objects if o.type != "MESH"]:
        bpy.data.objects.remove(o, do_unlink=True)

    select_only(meshes[0])
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return obj


def bbox(obj):
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    lo = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
    hi = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
    return lo, hi


def fit_size(obj, size=None, height=None):
    lo, hi = bbox(obj)
    dims = hi - lo
    if height:
        factor = height / max(dims.z, 1e-6)
    elif size:
        factor = size / max(dims.x, dims.y, dims.z, 1e-6)
    else:
        return 1.0
    select_only(obj)
    obj.scale = (factor, factor, factor)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return factor


def origin_to_base(obj):
    """Move geometry so the origin sits at the base centre (0, 0, 0)."""
    lo, hi = bbox(obj)
    offset = Vector(((lo.x + hi.x) * 0.5, (lo.y + hi.y) * 0.5, lo.z))
    obj.data.transform(Matrix.Translation(-offset))
    obj.location = (0.0, 0.0, 0.0)
    obj.data.update()


def cleanup_mesh(obj):
    """Remove doubles/degenerate faces before decimation.

    Raw TRELLIS.2 meshes often contain tiny spikes and degenerate faces that
    make a single Decimate pass stall at ~115k tris. Cleaning first lets the
    collapse reach the target instead of stalling.
    """
    select_only(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-5)
    try:
        bpy.ops.mesh.dissolve_degenerate()
    except TypeError:
        pass
    try:
        bpy.ops.mesh.normals_make_consistent(inside=False)
    except RuntimeError:
        pass
    bpy.ops.object.mode_set(mode="OBJECT")


def decimate(obj, target_tris):
    current = tri_count(obj.data)
    if current <= target_tris:
        return current
    # Reduce in ~2x steps. Large single steps collapse thin features
    # (spout/handle) into stretched fins and stall on dirty meshes.
    # Dirty multi-million-tri sources often shrink far less than 2x per pass,
    # so keep going until the budget is met (or progress stalls) instead of
    # giving up after a fixed pass count way above the target.
    for _ in range(60):
        if current <= target_tris:
            break
        step_target = max(target_tris, int(current * 0.5))
        select_only(obj)
        mod = obj.modifiers.new("NormalizeDecimate", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = max(step_target / float(current), 0.001)
        mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=mod.name)
        new_current = tri_count(obj.data)
        print(f"DECIMATE {new_current} tris (target {target_tris})")
        if new_current >= current * 0.99:
            current = new_current
            print(f"DECIMATE stalled at {current} tris (target {target_tris})")
            break
        current = new_current
    return current


def ensure_uvs(obj):
    if obj.data.uv_layers:
        return False
    select_only(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    try:
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
    except TypeError:
        bpy.ops.uv.smart_project()
    bpy.ops.object.mode_set(mode="OBJECT")
    return True


def make_collision_proxy(obj, name, col_tris):
    select_only(obj)
    bpy.ops.object.duplicate()
    proxy = bpy.context.view_layer.objects.active
    proxy.name = name + "-col"
    proxy.data = proxy.data.copy()
    proxy.data.name = name + "-col"
    proxy.data.materials.clear()
    decimate(proxy, col_tris)
    return proxy


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def normalize(
    input_path,
    name,
    size=None,
    height=None,
    tris=15000,
    col_tris=250,
    category="Props",
    out_dir=None,
    blend_dir=None,
    export=True,
    save_blend=True,
    fresh=False,
    keep_parts=False,
    uv=True,
    high_poly=False,
):
    if not os.path.isfile(input_path):
        raise FileNotFoundError(input_path)

    if fresh:
        clear_scene()

    imported = import_mesh_file(input_path)
    obj = merge_meshes(imported)
    obj.name = name
    obj.data.name = name

    tris_before = tri_count(obj.data)
    factor = fit_size(obj, size=size, height=height)
    origin_to_base(obj)
    cleanup_mesh(obj)
    if not high_poly and tris_before > 500000 and tris < 20000:
        print(f"WARNING: tris={tris} is very low for a {tris_before}-tri source; thin features may collapse. Use --high-poly or a higher budget.")

    # Decimate first, on the UV-free mesh. UV seams block Decimate collapse and
    # were why the old pipeline stalled at ~66k tris on 8.4M-tri sources.
    tris_after = tri_count(obj.data) if high_poly else decimate(obj, tris)

    # Collider from the decimated, still-UV-free mesh, so its own decimation
    # cannot be blocked by the visual's UV seams.
    # col_tris=0 exports the visual mesh alone. That is the input the TRELLIS
    # refine node needs: it calls trimesh.load(force="mesh"), which would merge a
    # -col proxy into the visual mesh and leave an inner shell.
    proxy = make_collision_proxy(obj, name, col_tris) if col_tris and col_tris > 0 else None

    # UV last, on the decimated surface only.
    unwrapped = ensure_uvs(obj) if uv else False

    budget_ok = (tris_after <= int(tris * 1.15)) if tris > 0 else True
    if not budget_ok:
        print(f"TRIS_BUDGET_EXCEEDED {tris_after} > {int(tris * 1.15)} (target {tris})")

    root = bpy.data.objects.new(name + "_Root", None)
    coll_name = "AI_" + category
    coll = bpy.data.collections.get(coll_name) or bpy.data.collections.new(coll_name)
    if coll.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(coll)
    if root.name not in coll.objects:
        coll.objects.link(root)
    for child in [obj] + ([proxy] if proxy else []):
        if child.name not in coll.objects:
            coll.objects.link(child)
        child.parent = root

    os.makedirs(BLEND_DIR if blend_dir is None else blend_dir, exist_ok=True)
    blend_path = os.path.join(
        BLEND_DIR if blend_dir is None else blend_dir, name + ".blend"
    )
    if save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)

    glb_path = None
    if export:
        sys.path.insert(0, os.path.join(SANDBOX, "blender"))
        from export_to_godot import export_collection

        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
            target = os.path.join(out_dir, name + ".glb")
            select_only(obj)
            if proxy:
                proxy.select_set(True)
            root.select_set(True)
            bpy.ops.export_scene.gltf(
                filepath=target, use_selection=True, export_format="GLB", export_apply=True
            )
            glb_path = target
        else:
            glb_path = export_collection(name, coll)

    lo, hi = bbox(obj)
    summary = {
        "name": name,
        "input": input_path,
        "glb": glb_path,
        "blend": blend_path if save_blend else None,
        "collection": coll_name,
        "root": root.name,
        "tris_before": tris_before,
        "tris_after": tris_after,
        "budget_ok": budget_ok,
        "high_poly": high_poly,
        "col_tris": tri_count(proxy.data) if proxy else 0,
        "scale_factor": round(factor, 6),
        "dims_m": [round(v, 3) for v in (hi - lo)],
        "materials": [m.name for m in obj.data.materials if m],
        "uv_generated": unwrapped,
    }
    print("NORMALIZE_JSON " + json.dumps(summary))
    return summary


def _cli():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    import argparse

    p = argparse.ArgumentParser(description="Normalize an AI mesh for SANDBOX")
    p.add_argument("--input", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--size", type=float, default=None, help="longest axis in metres")
    p.add_argument("--height", type=float, default=None, help="Z height in metres")
    p.add_argument("--tris", type=int, default=15000)
    p.add_argument("--col-tris", type=int, default=250)
    p.add_argument("--category", default="Props")
    p.add_argument("--out-dir", default=None)
    p.add_argument("--blend-dir", default=None)
    p.add_argument("--no-export", action="store_true")
    p.add_argument("--no-blend", action="store_true")
    p.add_argument("--keep-scene", action="store_true")
    p.add_argument("--no-uv", action="store_true",
                   help="skip UV generation (refine unwraps with xatlas anyway)")
    p.add_argument("--high-poly", action="store_true",
                   help="skip decimation; keep the cleaned source mesh as a high-poly source")
    args = p.parse_args(argv)

    normalize(
        args.input,
        args.name,
        size=args.size,
        height=args.height,
        tris=args.tris,
        col_tris=args.col_tris,
        category=args.category,
        out_dir=args.out_dir,
        blend_dir=args.blend_dir,
        export=not args.no_export,
        save_blend=not args.no_blend,
        fresh=not args.keep_scene,
        uv=not args.no_uv,
        high_poly=args.high_poly,
    )


if __name__ == "__main__":
    _cli()
