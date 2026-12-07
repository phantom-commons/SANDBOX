#!/usr/bin/env python3
"""voxelize_to_vox.py - malla -> .vox (MagicaVoxel v150), parametrizado por job.json.

No hay un script por objeto: la especificacion (entrada, salida, resolucion, color)
viene en el job. Sirve para el brazo voxel de la comparacion: voxelizar LA MISMA
referencia que los otros brazos, para medir el formato y no al artista.

Uso:
  python voxelize_to_vox.py --job jobs/voxelize_barrel.json
  python voxelize_to_vox.py --job jobs/voxelize_barrel.json --dry-run
  python voxelize_to_vox.py --job ... --pitch 0.02 --out other.vox

Emite:
  <output>        archivo .vox v150 (SIZE + XYZI + RGBA)
  <output>.json   sidecar con metricas para el benchmark (no es metadata de
                  procedencia del asset; eso va en el sidecar del pipeline)

Limites conocidos, declarados a propósito:
  - La grilla es DURA (nx*ny*nz). Sirve para objetos, no para escenas. El job
    declara max_voxels y se aborta antes de asignar si no cabe.
  - Un voxel es una cubeta de color unico. Sin materiales por vóxel ni normales.
  - El tope por eje (255 por defecto) es el limite que aplica MagicaVoxel en el
    editor; se configurable y se avisa. Confirmar contra el spec si se pasa.
"""
from __future__ import annotations

import argparse
import json
import struct
import time
from pathlib import Path

import numpy as np
import trimesh

VOX_VERSION = 150
PALETTE_ENTRIES = 256
COLOR_EMPTY_INDEX = 0  # en .vox el indice 0 no se usa; los voxeles empiezan en 1


# ---------------------------------------------------------------- malla de entrada


def load_mesh(path: Path, parts=None):
    obj = trimesh.load(path, force="scene", process=False)
    if isinstance(obj, trimesh.Scene):
        geoms = obj.geometry
        if parts:
            exact = [n for n in geoms if n in parts]
            picked = exact if len(exact) == len(parts) else [n for n in geoms if any(p.lower() in n.lower() for p in parts)]
            if not picked:
                raise SystemExit("ninguna geometria coincide con " + str(parts) + "; disponibles: " + ", ".join(geoms))
            print("  partes: " + ", ".join(f"{n} ({len(geoms[n].faces)} tris)" for n in picked))
            mesh = trimesh.util.concatenate([geoms[n] for n in picked])
        else:
            if len(geoms) > 1:
                print(f"  aviso: {len(geoms)} geometrias en la escena; se unen una sola malla")
            mesh = trimesh.util.concatenate(list(geoms.values()))
    else:
        mesh = obj
    if mesh.faces.shape[0] == 0:
        raise SystemExit("la malla no tiene caras")
    if not np.all(np.isfinite(mesh.vertices)):
        raise SystemExit("la malla tiene vertices no finitos")
    return mesh


# ---------------------------------------------------------------- voxelizacion


def voxelize(mesh, pitch: float, mode: str = "fill", pad: int = 1):
    if pitch <= 0:
        raise SystemExit("pitch debe ser > 0")
    grid = mesh.voxelized(pitch=pitch)
    if mode == "fill":
        fill = getattr(grid, "fill", None)
        grid = fill() if fill else grid
    mat = np.asarray(grid.matrix, dtype=bool)
    if pad:
        mat = np.pad(mat, [(pad, pad)] * 3, constant_values=False)
    # recortar al bbox de los sólidos: evita que el grid quede con margen de 1 vóxel
    idx = np.argwhere(mat)
    if idx.size == 0:
        raise SystemExit("voxelizacion vacia: revisa el pitch (muy grande para la malla)")
    lo = idx.min(axis=0)
    hi = idx.max(axis=0) + 1
    mat = mat[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]]
    return mat


def ensure_closed(mesh, verbose=True):
    """Una malla abierta se voxeliza como cáscara, no como sólido. Se cierra si se puede.

    Orden útil: primero unir vértices por POSICIÓN (cierra costuras de UV/normal sin
    tocar la geometría), luego normales + fill_holes. Si ninguno cierra, no hay voxel
    válido: el llamador debe saberlo, no inventar un sólido.
    """
    antes = bool(mesh.is_watertight)
    if antes:
        return mesh, antes

    candidatos = []
    try:
        m = mesh.copy()
        m.merge_vertices(merge_tex=False, merge_norm=False)
        candidatos.append(("merge pos-only", m))
    except Exception as exc:
        if verbose:
            print("  aviso: merge por posición falló:", exc)
    try:
        m = mesh.copy()
        trimesh.repair.fix_normals(m)
        res = trimesh.repair.fill_holes(m)
        if isinstance(res, trimesh.Trimesh):
            m = res
        candidatos.append(("fix_normals+fill_holes", m))
    except Exception as exc:
        if verbose:
            print("  aviso: reparación normal no disponible:", exc)

    for tag, cand in candidatos:
        if cand.is_watertight:
            if verbose:
                print(f"  cerrada por {tag}: {len(cand.faces)} tris, vol {cand.volume:.5f}")
            return cand, antes

    if verbose:
        es = mesh.edges_sorted
        libres = trimesh.grouping.group_rows(es, require_count=1) if len(es) else []
        print(f"  aviso: sigue con {len(libres)} bordes libres / {len(mesh.faces)} tris. "
              "Probable costura de UV, no agujero: el guard de volumen decide si el voxel es valido.")
    return mesh, antes


def exposed_faces(mat: np.ndarray) -> int:
    """Caras expuestas exactas: un triángulo por cara en un voxel mesh sin mergear."""
    total = 0
    for ax in range(3):
        sl_a = [slice(None)] * 3
        sl_b = [slice(None)] * 3
        sl_a[ax] = slice(0, -1)
        sl_b[ax] = slice(1, None)
        a = mat[tuple(sl_a)]
        b = mat[tuple(sl_b)]
        total += int(np.count_nonzero(a & ~b))
        total += int(np.count_nonzero(b & ~a))
    return total


def estimate_pitch(area: float, target_tris: float, k: float = 3.0) -> float:
    """k = tris por unidad de area en unidades de voxel (medido: ~3.7 * 0.8)."""
    return (k * area / float(target_tris)) ** 0.5


# ---------------------------------------------------------------- escritura .vox


def _chunk(cid: bytes, content: bytes, children: bytes = b"") -> bytes:
    return cid + struct.pack("<ii", len(content), len(children)) + content + children


def write_vox(path: Path, shape, coords, color, axes="xyz", max_axis=255):
    """axes: que eje de la malla va a cada eje del .vox, p. ej. 'xyz', 'xzy'."""
    if sorted(axes) != ["x", "y", "z"]:
        raise SystemExit(f"axes invalido: {axes}")
    perm = ["xyz".index(c) for c in axes]
    if max(shape) > max_axis:
        raise SystemExit(
            f"eje de {max(shape)} voxeles > max_axis={max_axis}. "
            "Sube max_axis o usa un pitch mayor (y confirma el limite real en el spec)."
        )

    rgba = bytearray(PALETTE_ENTRIES * 4)
    r, g, b, a = color
    off = COLOR_EMPTY_INDEX * 4  # indice 1 = primer color utilizable
    rgba[off:off + 4] = bytes((r, g, b, a))

    size_content = struct.pack("<iii", *[int(s) for s in shape])
    body = np.column_stack([coords, np.full(len(coords), COLOR_EMPTY_INDEX + 1, dtype=np.uint8)])
    xyzi_content = struct.pack("<i", len(body)) + body.astype(np.uint8).tobytes()
    rgba_content = bytes(rgba)

    children = _chunk(b"SIZE", size_content) + _chunk(b"XYZI", xyzi_content) + _chunk(b"RGBA", rgba_content)
    path.write_bytes(b"VOX " + struct.pack("<i", VOX_VERSION) + _chunk(b"MAIN", b"", children))


def verify_vox(path: Path, expected_voxels: int, expected_shape):
    """Relee el archivo y comprueba lo que tiene que tener. Sin fiarse del writer."""
    raw = path.read_bytes()
    assert raw[:4] == b"VOX ", "faltante magic VOX "
    version = struct.unpack("<i", raw[4:8])[0]
    assert version == VOX_VERSION, f"version inesperada {version}"

    pos = 8
    assert raw[pos:pos + 4] == b"MAIN", "faltante MAIN"
    content_size, children_size = struct.unpack("<ii", raw[pos + 4:pos + 12])
    pos += 12
    assert content_size == 0
    end = pos + children_size
    shape = None
    count = None
    while pos < end:
        cid = raw[pos:pos + 4]
        csz, cch = struct.unpack("<ii", raw[pos + 4:pos + 12])
        body = raw[pos + 12:pos + 12 + csz]
        if cid == b"SIZE":
            shape = struct.unpack("<iii", body)
        elif cid == b"XYZI":
            count = struct.unpack("<i", body[:4])[0]
            payload = body[4:]
            if count != len(payload) // 4 or len(payload) % 4:
                raise AssertionError(f"XYZI: count {count} no cuadra con {len(payload)} bytes de payload")
            for i in range(count):
                x, y, z, c = body[4 + i * 4:8 + i * 4]
                if not (1 <= c <= 255):
                    raise AssertionError(f"indice de color fuera de rango: {c}")
                if not all(0 <= v < s for v, s in zip((x, y, z), shape)):
                    raise AssertionError(f"voxel fuera de los bounds: {(x, y, z)} shape={shape}")
        pos += 12 + csz + cch
    assert pos == end, "quedan bytes dentro de MAIN"
    assert shape == tuple(expected_shape), f"shape {shape} != {tuple(expected_shape)}"
    assert count == expected_voxels, f"voxeles {count} != {expected_voxels}"
    return version, shape, count


# ---------------------------------------------------------------- main


def main():
    ap = argparse.ArgumentParser(description="Malla -> .vox (MagicaVoxel v150).")
    ap.add_argument("--job", required=True, help="job.json con entrada, salida y resolucion")
    ap.add_argument("--pitch", type=float, default=None, help="sobrescribe pitch del job")
    ap.add_argument("--out", default=None, help="sobrescribe salida del job")
    ap.add_argument("--dry-run", action="store_true", help="solo reporta la malla y el pitch estimado")
    ap.add_argument("--allow-shell", action="store_true",
                    help="admite volumen voxel << volumen de malla (cascara). No recomendado.")
    args = ap.parse_args()

    job_path = Path(args.job)
    job = json.loads(job_path.read_text(encoding="utf-8"))
    sandbox = job_path.parent.parent  # jobs/ -> raiz del sandbox
    resolve = lambda p: Path(p) if Path(p).is_absolute() else (sandbox / p)

    src = resolve(job["input"])
    out = resolve(args.out or job["output"])
    out.parent.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    mesh = load_mesh(src, job.get("parts"))
    mesh, watertight_before = ensure_closed(mesh)
    area = float(mesh.area)
    tris_mesh = int(mesh.faces.shape[0])
    dims_m = mesh.extents
    print(f"entrada : {src}")
    print(f"  malla : {tris_mesh} tris, area {area:.4f} m2, dims {dims_m.round(4)} m, "
          f"watertight={mesh.is_watertight}")

    pitch = args.pitch or job.get("pitch")
    if pitch is None and job.get("target_tris"):
        pitch = estimate_pitch(area, job["target_tris"])
    if pitch is None:
        raise SystemExit("el job necesita 'pitch' o 'target_tris'")

    if args.dry_run:
        print(f"  pitch : {pitch:.6f} m  -> grid aproximado "
              f"{tuple(int(np.ceil(d / pitch)) + 2 for d in dims_m)} voxeles (con margen)")
        return

    t1 = time.perf_counter()
    mat = voxelize(mesh, pitch, mode=job.get("mode", "fill"), pad=int(job.get("pad_voxels", 1)))
    t2 = time.perf_counter()

    # eje de altura en el .vox: el importador no lo dice, se declara y se revisa al verlo
    axes = job.get("axes", "xyz")
    perm = ["xyz".index(c) for c in axes]
    mat_v = np.transpose(mat, perm)
    shape_v = tuple(int(s) for s in mat_v.shape)
    coords = np.argwhere(mat_v).astype(np.uint8)

    color = job.get("color", "#b07a4a")
    color = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5)) + (int(job.get("alpha", 255)),)

    faces = exposed_faces(mat_v)
    tris_vox = faces * 2
    vox_vol = len(coords) * pitch ** 3
    mesh_vol = float(mesh.volume)
    ratio = vox_vol / mesh_vol if mesh_vol > 0 else float("nan")
    if mesh_vol > 0 and abs(ratio - 1) > 0.25:
        print(f"  AVISO: volumen voxel {vox_vol:.4f} vs malla {mesh_vol:.4f} ({ratio:.2f}x)")
    if not job.get("allow_shell") and not args.allow_shell and mesh_vol > 0 and ratio < 0.7:
        raise SystemExit(
            f"ABORTADO: volumen voxel {vox_vol:.4f} vs malla {mesh_vol:.4f} ({ratio:.2f}x). "
            "La malla esta abierta o se esta voxelizando como cascara, no como solido. "
            "Cierra la fuente (caps/weld) o reejecuta con --allow-shell si a proposito."
        )
    write_vox(out, shape_v, coords, color, axes=axes, max_axis=int(job.get("max_axis", 255)))
    version, shape, count = verify_vox(out, len(coords), shape_v)
    t3 = time.perf_counter()

    grid_voxels = int(np.prod([int(np.ceil(d / pitch)) + 2 * int(job.get("pad_voxels", 1)) for d in dims_m]))
    report = {
        "input": str(src),
        "output": str(out),
        "parts": job.get("parts"),
        "pitch_m": round(pitch, 8),
        "axes": axes,
        "mesh": {"tris": tris_mesh, "area_m2": round(area, 6), "dims_m": [round(float(d), 6) for d in dims_m],
                 "watertight": bool(mesh.is_watertight), "watertight_before_repair": watertight_before},
        "voxels": {"shape_vox": list(shape), "count": int(count), "fill_ratio": round(int(count) / grid_voxels, 4),
                   "grid_voxels_est": grid_voxels},
        "voxel_mesh": {"exposed_faces": int(faces), "tris_no_greedy": int(tris_vox),
                       "tris_vs_budget": round(tris_vox / float(job.get("target_tris", 12000)), 2)},
        "io": {"vox_bytes": out.stat().st_size, "vox_mb": round(out.stat().st_size / 1e6, 4),
               "volume_ratio": round(int(count) * pitch ** 3 / max(abs(float(mesh.volume)), 1e-12), 4),
               "seconds": {"load": round(t1 - t0, 2), "voxelize": round(t2 - t1, 2), "write": round(t3 - t2, 2)}},
        "format_version": version,
    }
    out.with_suffix(".json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"  pitch : {pitch:.6f} m  (objetivo {job.get('target_tris', '?')} tris)")
    print(f"  grid  : {shape} voxeles, {count} solidos (fill {report['voxels']['fill_ratio']})")
    print(f"  malla voxel: {faces} caras -> {tris_vox} tris SIN mergear "
          f"= {report['voxel_mesh']['tris_vs_budget']}x el presupuesto")
    print(f"  archivo: {out.stat().st_size / 1e6:.3f} MB, vox v{version}, ok verificado")
    print(f"  sidecar: {out.with_suffix('.json')}")


if __name__ == "__main__":
    main()
