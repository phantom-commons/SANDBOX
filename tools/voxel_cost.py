"""voxel_cost.py - estima el coste de representar una malla como vóxeles.

La calidad es un slider (low|medium|high|hero o 0..1), no un presupuesto
fijo de tris ni de MB. MB y tris son consecuencias. Opcionalmente una
especificación declarativa (--spec) aporta metadatos, semilla y calidad,
y se calculan spec_hash, seed derivado y plan_id.

  python voxel_cost.py --job jobs/voxel_cost_barrel.json --sweep
  python voxel_cost.py --job ... --quality high
  python voxel_cost.py --job ... --spec jobs/spec.json --quality medium

Modelo (medido):
    MB(p)  = 0.8 * A / p^2 * bytes_per_voxel / 1e6
    tris(p)= k * A / p^2
    p_detalle = f / n          (hard: debajo se pierde el rasgo)
    p_pantalla = 2*D / W       (soft: por debajo ya es píxel que no se ve)

El slider va de p_detalle (q=0, detalle justo) a min(p_detalle,p_pantalla)
(q=1, máximo útil). Si p_pantalla > p_detalle el detalle fija p y no hay
banda: avisa y usa --p para bajar calidad pierdete detalle.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

import trimesh

DEFAULT_K = 2.4
DEFAULT_N = 3
DEFAULT_BYTES_PER_VOXEL = 5
SHELL_FACTOR = 0.8
TIERS = {"low": 0.0, "medium": 0.4, "high": 0.75, "hero": 1.0}
TIER_ORDER = ["low", "medium", "high", "hero"]


def load_geometries(path: Path, parts):
    loaded = trimesh.load(str(path), force="scene")
    geoms = dict(loaded.geometry) if hasattr(loaded, "geometry") else {}
    if not geoms:
        geoms = {path.stem: trimesh.load(str(path), force="mesh")}
    if parts:
        missing = [x for x in parts if x not in geoms]
        if missing:
            raise SystemExit(f"partes no encontradas: {missing}\ndisponibles: {sorted(geoms)}")
        geoms = {x: geoms[x] for x in parts}
    return geoms


def canonical(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha(*parts):
    return hashlib.sha256("|".join(str(x) for x in parts).encode("utf-8")).hexdigest()


def spec_hashes(spec):
    base = {k: v for k, v in spec.items() if k not in ("seed", "quality")}
    spec_hash = sha(canonical(base))
    seed = spec.get("seed") or spec_hash[:16]
    return spec_hash, seed, base


def quality_p(q, p_detail, p_screen):
    """q 0..1. Devuelve (p, degenerada)."""
    p_min = min(p_detail, p_screen)
    if abs(p_detail - p_min) < 1e-12:
        return p_detail, True
    p_max = p_detail
    x = max(0.0, min(1.0, float(q)))
    return p_max + x * (p_min - p_max), False


def resolve_q(value):
    if value is None:
        return 1.0
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        pass
    key = str(value).lower()
    if key not in TIERS:
        raise SystemExit(f"quality desconocida: {value} (low|medium|high|hero|0..1)")
    return TIERS[key]


def metrics(area, f, p, px_per_m, k, bytes_vox, n, size, tms_max):
    tris = k * area / (p * p)
    mb = SHELL_FACTOR * area / (p * p) * bytes_vox / 1e6
    vox_f = f / p
    px_vox = px_per_m * p
    if vox_f + 1e-9 < n:
        status = f"detalle perdido ({vox_f:.1f} vox/f)"
    elif px_vox + 1e-9 < 2.0:
        status = f"detalle ok, pantalla {px_vox:.2f} px/vox"
    else:
        status = "ok"
    if tms_max and p < size / tms_max:
        status += f" | >{tms_max} vox/lado (TMS)"
    return {"p": p, "tris_voxel": tris, "est_mb": mb, "voxels_per_feature": vox_f,
            "px_per_voxel": px_vox, "status": status}


def main() -> None:
    ap = argparse.ArgumentParser(description="Coste voxel de una malla (estimación, sin construir).")
    ap.add_argument("--job", required=True)
    ap.add_argument("--quality", default=None, help="low|medium|high|hero o 0..1")
    ap.add_argument("--budget-mb", type=float, default=None, help="tope opcional: solo empuja a más grueso")
    ap.add_argument("--p", type=float, default=None, help="pitch absoluto (m): ignora el slider y puede perder detalle")
    ap.add_argument("--spec", default=None, help="spec.json declarativo (metadatos, semilla, calidad)")
    ap.add_argument("--sweep", action="store_true", help="tabla de los cuatro niveles de calidad")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    job_path = Path(args.job)
    job = json.loads(job_path.read_text(encoding="utf-8"))
    root = job_path.parent.parent

    def resolve(p):
        q = Path(p)
        return q if q.is_absolute() else (root / q)

    mesh_path = resolve(job["input"])
    if not mesh_path.exists():
        raise SystemExit(f"no existe la malla: {mesh_path}")

    spec = {}
    if args.spec:
        sp = resolve(args.spec)
        if not sp.exists():
            raise SystemExit(f"no existe el spec: {sp}")
        spec = json.loads(sp.read_text(encoding="utf-8"))

    k = float(job.get("k", DEFAULT_K))
    n = int(job.get("voxels_per_feature", DEFAULT_N))
    bytes_vox = int(job.get("bytes_per_voxel", DEFAULT_BYTES_PER_VOXEL))
    budget = args.budget_mb if args.budget_mb is not None else job.get("budget_mb")
    budget = float(budget) if budget else None
    width = float(spec.get("width_m", job["width_m"]))
    screen = float(spec.get("screen_px", job["screen_px"]))
    f_default = float(spec.get("f", job.get("f", 0.02)))
    tms = job.get("tms") or {}
    tms_max = int(tms.get("max_side", 0)) or None
    mesh_mb = mesh_path.stat().st_size / 1e6

    q_value = args.quality if args.quality is not None else spec.get("quality", job.get("quality"))
    q = resolve_q(q_value)
    spec_hash = seed = plan_id = None
    if spec:
        spec_hash, seed, _base = spec_hashes(spec)
        plan_id = sha(spec_hash, seed, q, args.p if args.p is not None else "")

    print(f"malla: {mesh_path}  ({mesh_mb:.3f} MB)")
    print(f"k={k}  n={n}  D={width} m  W={screen:.0f} px  f_default={f_default} m  {bytes_vox} B/vox")
    _q_label = (f"--p {args.p}" if args.p is not None else
                (args.quality or spec.get("quality") or job.get("quality") or "hero(default)"))
    print(f"quality={_q_label}  q={q:.2f}" + ("  (p absoluto)" if args.p is not None else ""))
    if spec_hash:
        print(f"spec: {spec.get('name','?')}  spec_hash={spec_hash[:16]}...  seed={seed}  plan_id={plan_id[:16]}...")
        print("  (asset_id final = H(plan_id | H(bytes de salida)); aquí solo el plan)")

    def p_for(area, f, p_override=None):
        p_detail = f / n
        p_screen = 2.0 * width / screen
        if p_override is not None:
            p, degenerate = p_override, False
        else:
            p, degenerate = quality_p(q, p_detail, p_screen)
        if budget and budget > 0:
            p_budget = math.sqrt(SHELL_FACTOR * area * bytes_vox / (budget * 1e6))
            p = max(p, p_budget)
        return p, p_detail, p_screen, degenerate

    geoms = load_geometries(mesh_path, job.get("parts"))
    if not geoms:
        raise SystemExit("la malla no tiene geometría")

    def row(area, f, p, size):
        return metrics(area, f, p, screen / width, k, bytes_vox, n, size, tms_max)

    if args.sweep:
        for name, geom in geoms.items():
            area = float(geom.area)
            size = float(max(geom.extents))
            f = float(spec.get("features", {}).get(name, f_default)) if isinstance(spec.get("features"), dict) else f_default
            p_detail = f / n
            p_screen = 2.0 * width / screen
            print(f"\n== {name}  A={area:.3f} m2  f={f*1000:.2f} mm  "
                  f"p_detalle={p_detail*1000:.2f}  p_pantalla={p_screen*1000:.2f} ==")
            print(f"{'nivel':10s} {'p mm':>7s} {'MB':>8s} {'tris':>9s} {'vox/f':>6s} {'px/vox':>7s}  estado")
            for tier in TIER_ORDER:
                p, deg = quality_p(TIERS[tier], p_detail, p_screen)
                m = row(area, f, p, size)
                print(f"{tier:10s} {p*1000:7.2f} {m['est_mb']:8.4f} {m['tris_voxel']:9.0f} "
                      f"{m['voxels_per_feature']:6.2f} {m['px_per_voxel']:7.2f}  {m['status']}")
            if deg:
                print("  (banda degenerada: p_detalle <= p_pantalla; el detalle fija p)")
        return

    rows = []
    for name, geom in geoms.items():
        area = float(geom.area)
        size = float(max(geom.extents))
        t_mesh = int(len(geom.faces))
        f = float(spec.get("features", {}).get(name, f_default)) if isinstance(spec.get("features"), dict) else f_default
        p, p_detail, p_screen, deg = p_for(area, f, args.p)
        m = row(area, f, p, size)
        m.update({"part": name, "area_m2": area, "tris_mesh": t_mesh, "f_m": f,
                  "p_detail": p_detail, "p_screen": p_screen, "degenerate": deg})
        rows.append(m)
        print(f"{name:14s} A={area:6.3f} T={t_mesh:5d} f={f*1000:6.2f}mm p={p*1000:6.2f}mm "
              f"MB={m['est_mb']:7.4f} tris={m['tris_voxel']:8.0f} vox/f={m['voxels_per_feature']:5.2f} "
              f"px/vox={m['px_per_voxel']:5.2f}  {m['status']}")

    tot_mb = sum(r["est_mb"] for r in rows)
    tot_tris = sum(r["tris_voxel"] for r in rows)
    print(f"\nTOTAL: {tot_mb:.4f} MB, {tot_tris:,.0f} tris")
    if budget:
        print(f"presupuesto MB (tope, no slider): {budget:.3f} -> "
              f"{'CUMPLE' if tot_mb <= budget else 'NO CUMPLE'}")
    print("MB/tris son consecuencias de p; el slider es la calidad. "
          "Tras generar: asset_id = H(plan_id | H(bytes)).")

    if not args.dry_run:
        report = {
            "input": str(mesh_path), "mesh_mb": mesh_mb, "k": k, "voxels_per_feature": n,
            "quality": (f"--p {args.p}" if args.p is not None else
                    (args.quality or spec.get("quality") or job.get("quality") or "hero(default)")),
            "q": q, "width_m": width, "screen_px": screen, "bytes_per_voxel": bytes_vox,
            "budget_mb": budget, "parts": rows,
            "total_est_mb": tot_mb, "total_tris_voxel": tot_tris,
            "spec_hash": spec_hash, "seed": seed, "plan_id": plan_id,
        }
        out = Path(job.get("out") or (job_path.with_name(job_path.stem + ".report.json")))
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"informe: {out}")


if __name__ == "__main__":
    main()
