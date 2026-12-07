"""
bake_lowprobe.py  -  "?Por que la malla baja del Tree sale como confeti y sin tronco?"
=====================================================================================

QUE ES
------
Diagnostico de Blender. Hipotesis: el voxel adaptativo parte de la malla de 245k tris, que
es una CASCARA fina (grosor ~ 1 voxel de 0.0057). Al re-sellar con un voxel mas grueso
(0.0138) esa cascara es mas fina que el voxel y se rompe en laminas sueltas (confeti), y el
tronco, que en TRELLIS suele ser una superficie delgada, desaparece.

Prueba 4 formas de obtener ~13k tris y mide, para cada una:
  tris, componentes sueltas, % de tris en la mayor, y si hay TRONCO (una pieza que toca la
  base y mide >= 30 % de la altura).

  D1/D2/D3  voxel remesh DIRECTO desde la alta limpia, con voxel 0.0245 / 0.035 / 0.05
            (la cascara de salida mide ~1 voxel, asi que ya es del grosor del voxel)
  S1        desde la malla de 245k: SOLIDIFY (engrosa a 2 voxels objetivo) y luego voxel 0.0245
            (el "engrosar antes de bajar" que evita romper la cascara)

No escribe nada en assets/. Tarda unos minutos (copias de la alta de 8.7M tris).

COMO USARLO (desde SANDBOX)
---------------------------
  blender -b --factory-startup --python tools/bake_lowprobe.py -- --high <alta.glb>

Pegar la linea  PROBE_JSON  completa, sin resumir.
"""
import argparse
import json
import os
import sys

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake_asset as B  # noqa: E402


def components(obj):
    """Devuelve lista de (n_caras, zmin, zmax) por componente conectada."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    seen = set()
    out = []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack = [f]
        seen.add(f.index)
        n, zmin, zmax = 0, 1e9, -1e9
        while stack:
            cur = stack.pop()
            n += len(cur.verts) - 2
            for v in cur.verts:
                zmin = min(zmin, v.co.z)
                zmax = max(zmax, v.co.z)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in seen:
                        seen.add(nf.index)
                        stack.append(nf)
        out.append((n, zmin, zmax))
    bm.free()
    return out


def report(obj, z0, height):
    comps = components(obj)
    tris = sum(c[0] for c in comps)
    big = max(c[0] for c in comps) if comps else 0
    trunk = [c for c in comps if c[1] <= z0 + 0.05 * height and (c[2] - c[1]) >= 0.30 * height]
    return {"tris": tris, "componentes": len(comps),
            "pct_mayor": round(100.0 * big / max(tris, 1), 1),
            "troncos": len(trunk),
            "tris_tronco": sum(c[0] for c in trunk)}


def clean(obj):
    B.select_only(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-5)
    bpy.ops.mesh.delete_loose()
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def dup(src, name):
    o = src.copy()
    o.data = src.data.copy()
    o.name = name
    bpy.context.collection.objects.link(o)
    return o


def drop(obj):
    mesh = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(mesh)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--high", required=True)
    a = ap.parse_args(argv)

    B.clear_scene()
    high = B.merge_to_one_mesh(B.import_file(os.path.abspath(a.high)), "HighPoly")
    base = dup(high, "Base")
    clean(base)
    lo, hi = B.bounds(base)
    z0, height = lo.z, hi.z - lo.z
    out = {"alta_tris": B.tri_count(high), "limpia_tris": B.tri_count(base),
           "altura": round(height, 4), "diag": round((hi - lo).length, 4)}

    # malla de 245k (como el bake actual) para la variante S1
    shell = dup(base, "Shell245k")
    B.voxel_remesh(shell, (hi - lo).length / 300.0)
    out["cascara_245k"] = report(shell, z0, height)

    for label, vox in (("D1_directo_0.0245", 0.0245), ("D2_directo_0.035", 0.035),
                       ("D3_directo_0.05", 0.05)):
        o = dup(base, label)
        B.voxel_remesh(o, vox)
        out[label] = report(o, z0, height)
        drop(o)

    s = dup(shell, "S1")
    mod = s.modifiers.new("Solid", "SOLIDIFY")
    mod.thickness = 0.05
    mod.offset = 0.0
    B.select_only(s)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    B.voxel_remesh(s, 0.0245)
    out["S1_solidify_0.05_luego_voxel_0.0245"] = report(s, z0, height)
    print("PROBE_JSON " + json.dumps(out))


if __name__ == "__main__":
    main()
