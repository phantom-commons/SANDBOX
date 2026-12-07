"""
bake_bisect.py  -  "?Que par de mallas hace fallar el bake: la baja del Tree, la alta, o ambas?"
=======================================================================================

QUE ES
------
Diagnostico de Blender. La esfera hornea bien y el Tree no (ni a 64 px; UV y alineacion estan
bien: DIAG_JSON / DIAG2_JSON). Este script prepara el MISMO par que bake_asset.py (alta del
Tree + baja voxel adaptativa + UV) y prueba combinaciones con piezas "buenas" conocidas:

  V0_tal_cual          Tree baja + Tree alta (lo que falla)
  V1_samples_4         igual, con 4 muestras en vez de 1
  V2_cage_grande       igual, cage 0.5 (por si la extrusion es el problema)
  V3_baja_invertida    igual, con las normales de la baja volteadas
  V4_esfera_vs_alta    esfera BUENA (con UV) como baja  vs  alta del Tree
                       -> si funciona, la ALTA es buena y el culpable es la BAJA del Tree
  V5_baja_vs_sintetica baja del Tree vs alta SINTETICA (la misma baja subdividida y con ruido)
                       -> si funciona, la BAJA es buena y el culpable es la ALTA del Tree

Cada variante imprime variacion / pixeles_con_dato / color medio a 128 px. Tarda ~2 min
(la mayor parte es el voxel remesh de 8.7M tris). No escribe nada en assets/.

COMO USARLO (desde SANDBOX)
---------------------------
  blender -b --factory-startup --python tools/bake_bisect.py -- --high <alta.glb> --faces 13180 --target-size 3

(--high = el GLB crudo de TRELLIS, igual que en el bake del Tree.)
Pegar la linea  BISECT_JSON  completa, sin resumir.
"""
import argparse
import json
import os
import random
import sys
import tempfile

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake_asset as B  # noqa: E402

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None


def mean_color(img):
    if np is None:
        return None
    px = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(px)
    return [round(float(x), 3) for x in px.reshape(-1, 4)[:, :3].mean(axis=0)]


def try_bake(label, low, high, cage, samples, size=128):
    """Hornea un normal con el par (low activa, high seleccionada) y devuelve metricas."""
    try:
        B.configure_bake(cage, 16)
        _, tn = B.make_bake_material(low)
        img = B.bake_map(low, high, tn, "normal", size, samples,
                         os.path.join(tempfile.gettempdir(), f"bisect_{label}.png"),
                         mode="internal")
        return {"variacion": round(B.image_variation(img), 4),
                "pixeles_con_dato": round(B.image_hits(img), 4),
                "color_medio": mean_color(img)}
    except BaseException as exc:  # noqa: BLE001
        return {"error": f"{type(exc).__name__}: {exc}"[:200]}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--high", required=True)
    ap.add_argument("--faces", type=int, default=13180)
    ap.add_argument("--target-size", type=float, default=3.0)
    a = ap.parse_args(argv)

    B.clear_scene()
    high = B.merge_to_one_mesh(B.import_file(os.path.abspath(a.high)), "HighPoly")
    low = B.make_low_from_high(high, a.faces, 0.0)
    B.rescale_both([low, high], a.target_size)
    B.ensure_uv(low)
    high.data.materials.clear()
    if not high.data.uv_layers:
        high.data.uv_layers.new(name="UV_Source")
    lo, hi = B.bounds(low)
    size = max(max(hi - lo), 1e-6)
    cage = size * 0.02
    out = {"low_tris": B.tri_count(low), "high_tris": B.tri_count(high)}

    out["V0_tal_cual"] = try_bake("v0", low, high, cage, 1)
    out["V1_samples_4"] = try_bake("v1", low, high, cage, 4)
    out["V2_cage_grande"] = try_bake("v2", low, high, 0.5, 4)

    B.select_only(low)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.flip_normals()
    bpy.ops.object.mode_set(mode="OBJECT")
    out["V3_baja_invertida"] = try_bake("v3", low, high, cage, 4)
    B.select_only(low)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.flip_normals()
    bpy.ops.object.mode_set(mode="OBJECT")

    # V4: esfera buena (con UV) como baja contra la alta del Tree
    center = (lo + hi) / 2
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=size * 0.6, location=center)
    sph = bpy.context.active_object
    sph.name = "SphereLow"
    B.ensure_uv(sph)
    out["V4_esfera_vs_alta"] = try_bake("v4", sph, high, size * 0.5, 4)

    # V5: alta sintetica = la baja del Tree subdividida y con ruido
    syn = low.copy()
    syn.data = low.data.copy()
    syn.name = "SyntheticHigh"
    bpy.context.collection.objects.link(syn)
    B.select_only(syn)
    mod = syn.modifiers.new("sub", "SUBSURF")
    mod.levels = 1
    mod.render_levels = 1
    bpy.ops.object.modifier_apply(modifier=mod.name)
    random.seed(2)
    for v in syn.data.vertices:
        v.co += v.normal * random.uniform(-0.01, 0.01) * size
    syn.data.materials.clear()
    if not syn.data.uv_layers:
        syn.data.uv_layers.new(name="UV_Source")
    out["V5_baja_vs_sintetica"] = try_bake("v5", low, syn, cage, 4)

    print("BISECT_JSON " + json.dumps(out))


if __name__ == "__main__":
    main()
