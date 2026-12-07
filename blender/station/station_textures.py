"""Procedural textures for the metro station platform.

Reuses the noise/save helpers from the vagon generator so both assets share the
same look and stay dependency-free.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "vagon"))
from vagon_textures import _save, fbm, box_blur, _hex  # noqa: E402


def _rgh(name, rough, outdir):
    """Save a 2D roughness map as a 3-channel Non-Color PNG."""
    rgb = np.repeat(np.clip(rough, 0.0, 1.0)[..., None], 3, axis=2)
    return _save(name, rgb, outdir, srgb=False)


def _tile_grid(size, n, grout_px):
    """Grout mask + per-tile id + tile pixel size."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.int32)
    t = size // n
    tx = (xx // t) % n
    ty = (yy // t) % n
    gx = (xx % t) < grout_px
    gy = (yy % t) < grout_px
    return (gx | gy), ty * n + tx, t


def make_wall(size, outdir):
    grout, idx, _t = _tile_grid(size, 4, 3)
    base = _hex(234, 230, 217)
    rng = np.random.default_rng(7)
    tint = rng.uniform(-0.030, 0.030, size=(16,)).astype(np.float32)
    col = np.empty((size, size, 3), np.float32)
    col[:] = base
    col *= (1.0 + tint[idx])[..., None]

    # grime creeping up from the platform
    yy = np.linspace(1.0, 0.0, size, dtype=np.float32)[:, None]
    col *= (1.0 - 0.13 * (yy ** 2))[..., None]

    col[grout] = _hex(158, 154, 144)

    n = fbm(size, 6, 4, seed=11)
    col *= (0.965 + 0.070 * n)[..., None]

    rough = np.where(grout, 0.92, 0.28).astype(np.float32)
    rough += 0.12 * fbm(size, 8, 3, seed=3)
    return (_save("station_wall_col", col, outdir),
            _rgh("station_wall_rgh", rough, outdir))


def make_floor(size, outdir):
    grout, idx, _t = _tile_grid(size, 2, 4)
    rng = np.random.default_rng(21)
    tint = rng.uniform(-0.055, 0.055, size=(4,)).astype(np.float32)
    base = _hex(78, 80, 85)
    col = np.empty((size, size, 3), np.float32)
    col[:] = base
    col *= (1.0 + tint[idx])[..., None]

    # granite speckle
    speck = fbm(size, 24, 3, seed=5)
    col *= (0.88 + 0.30 * speck)[..., None]
    dots = (fbm(size, 90, 2, seed=9) > 0.86).astype(np.float32)
    dots = box_blur(dots, 1)
    col += dots[..., None] * 0.16

    col[grout] = _hex(44, 45, 48)

    rough = np.where(grout, 0.9, 0.42).astype(np.float32)
    rough += 0.10 * fbm(size, 12, 3, seed=13)
    return (_save("station_floor_col", col, outdir),
            _rgh("station_floor_rgh", rough, outdir))


def make_ceiling(size, outdir):
    n = 4
    t = size // n
    yy, xx = np.mgrid[0:size, 0:size].astype(np.int32)
    seam = (((xx % t) < 3) | ((yy % t) < 3))
    col = np.empty((size, size, 3), np.float32)
    col[:] = _hex(226, 226, 222)
    col *= (0.985 + 0.02 * fbm(size, 8, 3, seed=17))[..., None]
    col[seam] = _hex(168, 168, 165)
    rough = np.full((size, size), 0.72, np.float32)
    rough[seam] = 0.85
    return (_save("station_ceiling_col", col, outdir),
            _rgh("station_ceiling_rgh", rough, outdir))


def generate(outdir):
    os.makedirs(outdir, exist_ok=True)
    out = {}
    wc, wr = make_wall(1024, outdir)
    out["wall_col"], out["wall_rgh"] = wc, wr
    fc, fr = make_floor(1024, outdir)
    out["floor_col"], out["floor_rgh"] = fc, fr
    cc, cr = make_ceiling(1024, outdir)
    out["ceil_col"], out["ceil_rgh"] = cc, cr
    print("STATION_TEX", len(out))
    return out
