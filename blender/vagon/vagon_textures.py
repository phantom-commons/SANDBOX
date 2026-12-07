"""Procedural, tileable texture generation for the vagon interior.

Everything is generated with numpy and saved as PNG through bpy, so the
project has no external texture dependencies (the originals were missing).
"""
import os
import numpy as np
import bpy


# --------------------------------------------------------------------------- #
# noise helpers
# --------------------------------------------------------------------------- #
def _bilinear_grid(g, size):
    f = g.shape[0]
    x = np.linspace(0, f, size, endpoint=False, dtype=np.float32)
    x0 = np.floor(x).astype(np.int32)
    fx = (x - x0).astype(np.float32)
    x1 = (x0 + 1) % f
    y = x.copy()
    y0 = x0
    fy = fx
    y1 = x1
    sx = fx * fx * (3.0 - 2.0 * fx)
    sy = fy * fy * (3.0 - 2.0 * fy)
    v00 = g[np.ix_(y0, x0)]
    v10 = g[np.ix_(y0, x1)]
    v01 = g[np.ix_(y1, x0)]
    v11 = g[np.ix_(y1, x1)]
    top = v00 * (1.0 - sx) + v10 * sx
    bot = v01 * (1.0 - sx) + v11 * sx
    return top * (1.0 - sy) + bot * sy


def fbm(size, base_freq=4, octaves=5, seed=0, persistence=0.5, aspect=(1.0, 1.0)):
    """Tileable fractal noise in [0,1]."""
    rng = np.random.default_rng(seed)
    total = np.zeros((size, size), np.float32)
    amp, norm = 1.0, 0.0
    f = base_freq
    for _ in range(octaves):
        fx = max(1, int(round(f * aspect[0])))
        fy = max(1, int(round(f * aspect[1])))
        g = rng.random((fy, fx)).astype(np.float32)
        total += amp * _bilinear_grid(g, size)
        norm += amp
        amp *= persistence
        f *= 2
    return total / norm


def box_blur(a, r):
    if r < 1:
        return a
    k = 2 * r + 1
    for axis in (0, 1):
        pad = [(r, r) if ax == axis else (0, 0) for ax in range(2)]
        p = np.pad(a, pad, mode="wrap")
        c = np.cumsum(p, axis=axis, dtype=np.float32)
        c = np.concatenate(
            [np.zeros_like(np.take(c, [0], axis=axis)), c], axis=axis)
        n = c.shape[axis]
        out = (np.take(c, np.arange(k, n), axis=axis)
               - np.take(c, np.arange(0, n - k), axis=axis)) / float(k)
        a = out
    return a


def streak(size, seed, vertical=True, length=48):
    """Directional scratch/brushed streaks."""
    rng = np.random.default_rng(seed)
    n = size
    a = rng.random((n, n)).astype(np.float32)
    for _ in range(3):
        if vertical:
            a = box_blur(a, length // 4)
            a = np.repeat(a[:1, :], n, axis=0) * 0.6 + a * 0.4
        else:
            a = box_blur(a, length // 4)
            a = np.repeat(a[:, :1], n, axis=1) * 0.6 + a * 0.4
    lo, hi = a.min(), a.max()
    return (a - lo) / max(hi - lo, 1e-5)


def _save(name, rgb, outdir, srgb=True, rough=False):
    """rgb: (size,size,3) float 0..1 -> PNG via bpy."""
    size = rgb.shape[0]
    img = bpy.data.images.new(name, width=size, height=size, alpha=False)
    if srgb:
        img.colorspace_settings.name = "sRGB"
    else:
        img.colorspace_settings.name = "Non-Color"
    rgba = np.ones((size, size, 4), np.float32)
    rgba[:, :, :3] = np.clip(rgb, 0.0, 1.0)
    img.pixels.foreach_set(rgba.ravel())
    path = os.path.join(outdir, name + ".png")
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return path


def _mix(a, b, t):
    t = t[..., None]
    return a * (1.0 - t) + b * t


def _hex(r, g, b):
    return np.array([r, g, b], np.float32) / 255.0


# --------------------------------------------------------------------------- #
# textures
# --------------------------------------------------------------------------- #
def make_panel(size, outdir):
    """Painted metal wall panel: seams every 0.5 m, rivets, grime, scuffs."""
    base = _hex(174, 177, 170)
    grime = _hex(96, 92, 82)
    dirt = fbm(size, 3, 6, seed=11)
    dirt = np.clip((dirt - 0.42) * 2.2, 0, 1)
    dirt = box_blur(dirt, size // 128) * 0.38
    col = _mix(np.ones_like(base) * base, np.ones_like(base) * grime, dirt)

    # vertical brushed streaks
    br = streak(size, seed=3, vertical=True, length=64)
    col *= (0.98 + 0.03 * br)[..., None]

    # fine grain
    grain = fbm(size, 128, 2, seed=5)
    col *= (0.985 + 0.03 * grain)[..., None]

    # horizontal panel seams at v = 0 and v = 0.5 (1 m tiles -> 0.5 m panels)
    yy = np.arange(size, dtype=np.float32)
    for cy in (0, size // 2):
        d = np.abs(((yy - cy + size // 2) % size) - size // 2)
        groove = np.clip(1.0 - d / 3.0, 0, 1)          # dark groove
        lip = np.clip(1.0 - np.abs(d - 5.0) / 2.5, 0, 1)  # bright lip
        col *= (1.0 - 0.42 * groove)[:, None, None]
        col += (0.16 * lip)[:, None, None]

    # rivets along the seams
    rng = np.random.default_rng(9)
    xx = np.arange(size, dtype=np.float32)
    X, Y = np.meshgrid(xx, yy)
    for cy in (0, size // 2):
        for rx in range(size // 16, size, size // 8):
            d = np.sqrt((X - rx) ** 2 + ((Y - cy + size // 2) % size - size // 2) ** 2)
            head = np.clip(1.0 - d / 6.0, 0, 1) ** 0.6
            rim = np.clip(1.0 - np.abs(d - 6.0) / 1.5, 0, 1)
            shade = 1.0 + 0.18 * head - 0.30 * rim
            col *= shade[..., None]
            col += (0.10 * np.clip(1.0 - np.abs(d - 2.0) / 2.0, 0, 1))[..., None]

    # random scuffs / scratches
    for i in range(14):
        x0 = rng.integers(0, size)
        y0 = rng.integers(0, size)
        ln = rng.integers(20, 140)
        ang = rng.normal(0.0, 0.25)
        for t in range(ln):
            x = int(x0 + t * np.cos(ang)) % size
            y = int(y0 + t * np.sin(ang)) % size
            col[max(0, y - 1):y + 2, max(0, x - 1):x + 2] *= 0.975

    rough = 0.55 + 0.25 * dirt + 0.10 * br
    return col, np.clip(rough, 0, 1)


def make_floor(size, outdir):
    """Dark speckled linoleum with scuffs and tile seams."""
    base = _hex(70, 80, 86)
    dark = _hex(38, 44, 48)
    light = _hex(96, 104, 106)
    n1 = fbm(size, 4, 6, seed=21)
    n2 = fbm(size, 32, 3, seed=22)
    col = _mix(np.ones_like(base) * base, np.ones_like(base) * dark, np.clip(n1 * 1.2 - 0.1, 0, 1))
    col = _mix(col, np.ones_like(base) * light, np.clip((n2 - 0.72) * 3.0, 0, 1) * 0.7)

    # speckle
    rng = np.random.default_rng(23)
    spk = rng.random((size, size)).astype(np.float32)
    col += (spk > 0.985)[..., None] * 0.10
    col -= (spk < 0.015)[..., None] * 0.10

    # tile seams every 0.5 m
    xx = np.arange(size, dtype=np.float32)
    for c in (0, size // 2):
        d = np.abs(((xx - c + size // 2) % size) - size // 2)
        g = np.clip(1.0 - d / 2.0, 0, 1)
        col *= (1.0 - 0.35 * g)[None, :, None]
        col *= (1.0 - 0.35 * g)[:, None, None]

    # worn scuff arcs
    for i in range(14):
        cx, cy = rng.integers(0, size, 2)
        r = rng.integers(30, 160)
        X, Y = np.meshgrid(xx, xx)
        d = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2)
        ring = np.clip(1.0 - np.abs(d - r) / 3.0, 0, 1)
        col += (ring * 0.05)[..., None]

    rough = 0.42 + 0.28 * n1
    return col, np.clip(rough, 0, 1)


def make_seat(size, outdir):
    """Teal vinyl bench upholstery with seams and wear."""
    base = _hex(146, 44, 42)
    dark = _hex(96, 24, 24)
    light = _hex(188, 82, 74)
    n = fbm(size, 6, 5, seed=31)
    col = _mix(np.ones_like(base) * base, np.ones_like(base) * dark, np.clip(n * 0.85 - 0.05, 0, 1))
    col = _mix(col, np.ones_like(base) * light, np.clip((n - 0.7) * 2.5, 0, 1) * 0.5)

    # vinyl weave
    xx = np.arange(size, dtype=np.float32)
    X, Y = np.meshgrid(xx, xx)
    weave = (np.sin(X * 0.9) * np.sin(Y * 0.9)) * 0.5 + 0.5
    col *= (0.96 + 0.07 * weave)[..., None]

    # stitched seams every 0.25 m
    for c in range(0, size, size // 4):
        d = np.abs(((xx - c + size // 2) % size) - size // 2)
        st = np.clip(1.0 - d / 2.0, 0, 1)
        col *= (1.0 - 0.28 * st)[None, :, None]
        # stitch dashes
        dash = (np.arange(size) % 14 < 7).astype(np.float32)
        col += (st[None, :, None] * dash[None, :, None] * 0.06)

    # shine / wear patches
    wear = np.clip(fbm(size, 8, 4, seed=33) - 0.55, 0, 1) * 1.6
    col = _mix(col, np.ones_like(base) * light, np.clip(wear, 0, 1) * 0.35)

    rough = 0.35 + 0.25 * (1.0 - wear)
    return col, np.clip(rough, 0, 1)


def make_ceiling(size, outdir):
    """Off-white perforated ceiling panel."""
    base = _hex(206, 203, 194)
    dark = _hex(140, 138, 130)
    n = fbm(size, 4, 5, seed=41)
    col = _mix(np.ones_like(base) * base, np.ones_like(base) * dark, np.clip(n * 0.5, 0, 1) * 0.4)

    # perforation dots
    xx = np.arange(size, dtype=np.float32)
    X, Y = np.meshgrid(xx, xx)
    step = size // 32
    dx = ((X + step / 2) % step) - step / 2
    dy = ((Y + step / 2) % step) - step / 2
    d = np.sqrt(dx ** 2 + dy ** 2)
    hole = np.clip(1.0 - d / 2.0, 0, 1)
    col *= (1.0 - 0.55 * hole)[..., None]

    # panel seams
    for c in (0, size // 2):
        dd = np.abs(((xx - c + size // 2) % size) - size // 2)
        g = np.clip(1.0 - dd / 2.0, 0, 1)
        col *= (1.0 - 0.30 * g)[None, :, None]
        col *= (1.0 - 0.30 * g)[:, None, None]

    rough = 0.6 + 0.2 * n
    return col, np.clip(rough, 0, 1)


def make_metal(size, outdir):
    """Brushed stainless steel."""
    base = _hex(150, 152, 154)
    n = streak(size, seed=51, vertical=False, length=64)
    n2 = streak(size, seed=52, vertical=False, length=24)
    col = np.ones_like(base) * base * (0.82 + 0.30 * n)[..., None]
    col *= (0.97 + 0.06 * n2)[..., None]
    rough = 0.18 + 0.22 * n
    return col, np.clip(rough, 0, 1)


def generate(outdir):
    os.makedirs(outdir, exist_ok=True)
    out = {}
    specs = {
        "panel": (make_panel, 1024),
        "floor": (make_floor, 1024),
        "seat": (make_seat, 512),
        "ceiling": (make_ceiling, 512),
        "metal": (make_metal, 512),
    }
    for name, (fn, size) in specs.items():
        col, rough = fn(size, outdir)
        out[name + "_col"] = _save("vagon_%s_col" % name, col, outdir, srgb=True)
        out[name + "_rgh"] = _save("vagon_%s_rgh" % name, np.repeat(rough[..., None], 3, axis=2),
                                   outdir, srgb=False)
        print("TEX", name, "ok")
    return out
