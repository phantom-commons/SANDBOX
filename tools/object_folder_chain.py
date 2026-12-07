"""Generic object-folder -> textured GLB pipeline. No object-specific values.

Input contract: a folder containing pictures of one object, plus an optional
brief.json. The brief is data (per-object); this script is the process.

    my_object/
      brief.json        (optional)
      hero.jpg          (optional; else best image is auto-picked)
      refs/*.jpg        (optional extra references)

brief.json keys (all optional):
    name         asset name, e.g. "Crate"          (default: slug of folder)
    height_m     real height in metres             (else size_m, else 1 m)
    size_m       longest axis in metres
    hero_image   filename/path inside the folder to use as the Trellis input
    category     normalize collection category     (default "Props")
    pipeline     TRELLIS pipeline                  (default asset_chain's)
    remesh       remesh resolution                 (default asset_chain's)
    tris         visual triangle budget            (default asset_chain's)
    col_tris     collider triangle budget          (default asset_chain's)
    no_texture   true -> geometry-only run         (default false)
    texture_size, texture_steps, timeout_sec       (asset_chain knobs)
    description, must_keep, avoid
                 recorded in the run summary/board title for review gates;
                 they do NOT change Trellis (image-to-mesh takes one picture)

What it does:
    1. scan folder, sniff real formats by magic bytes, dedupe by sha256
    2. convert unique images to PNG in a staging refs/ folder
    3. build a PureRef board (.pur + preview) from refs/ for review
    4. pick the hero image (brief hero_image, else largest picture)
    5. run tools/asset_chain.ps1 on the hero image
    6. print one OBJECT_RUN_JSON summary line

Usage:
    <modly-venv-python> tools/object_folder_chain.py C:/path/to/object_folder
    <modly-venv-python> tools/object_folder_chain.py C:/path/to/object_folder --dry-run

Use the Modly venv python (has Pillow) so WebP/odd extensions convert cleanly:
    %APPDATA%\\Modly\\dependencies\\venv\\Scripts\\python.exe
"""

import argparse
import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

SANDBOX = Path(__file__).resolve().parent.parent
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}


# --------------------------------------------------------------------------- #
# image sniffing / sizing (no Pillow required for the common formats)
# --------------------------------------------------------------------------- #
def sniff_format(data: bytes) -> str:
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if data[:2] == b"BM":
        return "bmp"
    return "unknown"


def image_size(path: Path, fmt: str):
    """(width, height) or (0, 0) if not parseable without Pillow."""
    try:
        data = path.read_bytes()
    except OSError:
        return (0, 0)
    try:
        if fmt == "png" and len(data) >= 24:
            return struct.unpack(">II", data[16:24])
        if fmt == "gif" and len(data) >= 10:
            return struct.unpack("<HH", data[6:10])
        if fmt == "bmp" and len(data) >= 26:
            w, h = struct.unpack("<ii", data[18:26])
            return (abs(w), abs(h))
        if fmt == "webp":
            off = 12
            while off + 8 <= len(data):
                typ = data[off:off + 4].decode("latin1")
                size = struct.unpack("<I", data[off + 4:off + 8])[0]
                chunk = data[off + 8:off + 8 + size]
                if typ == "VP8X" and len(chunk) >= 10:
                    w = struct.unpack("<I", chunk[4:7] + b"\x00")[0] + 1
                    h = struct.unpack("<I", chunk[7:10] + b"\x00")[0] + 1
                    return (w, h)
                if typ == "VP8L" and len(chunk) >= 5:
                    v = struct.unpack("<I", chunk[1:5])[0]
                    return ((v & 0x3FFF) + 1, ((v >> 14) & 0x3FFF) + 1)
                if typ == "VP8 " and len(chunk) >= 10:
                    w = struct.unpack("<H", chunk[6:8])[0] & 0x3FFF
                    h = struct.unpack("<H", chunk[8:10])[0] & 0x3FFF
                    return (w, h)
                off += 8 + size + (size & 1)
        if fmt == "jpeg":
            i = 2
            while i + 9 < len(data):
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                if marker in (0xC0, 0xC1, 0xC2):
                    h, w = struct.unpack(">HH", data[i + 5:i + 9])
                    return (w, h)
                if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                    i += 2
                    continue
                seg = struct.unpack(">H", data[i + 2:i + 4])[0]
                i += 2 + seg
    except Exception:
        pass
    return (0, 0)


def slugify(text: str) -> str:
    text = re.sub(r"[^\w\-]+", "_", text.strip(), flags=re.UNICODE)
    text = re.sub(r"_+", "_", text).strip("_")
    if not text:
        return "Object"
    return "".join(part[:1].upper() + part[1:] for part in text.split("_") if part)


# --------------------------------------------------------------------------- #
# folder scan
# --------------------------------------------------------------------------- #
def scan_folder(folder: Path):
    files = [p for p in folder.rglob("*")
             if p.is_file() and p.suffix.lower() in IMAGE_EXTS]
    seen, unique, duplicates = {}, [], []
    for p in sorted(files):
        try:
            data_hash = hashlib.sha256(p.read_bytes()).hexdigest()
        except OSError:
            continue
        fmt = sniff_format(p.read_bytes()[:64] if p.exists() else b"")
        # re-read header properly (first bytes only are enough for sniffing)
        with open(p, "rb") as fh:
            fmt = sniff_format(fh.read(64))
        w, h = image_size(p, fmt)
        info = {
            "path": str(p),
            "name": p.name,
            "bytes": p.stat().st_size,
            "sha256": data_hash,
            "format": fmt,
            "width": w,
            "height": h,
            "pixels": w * h,
        }
        if data_hash in seen:
            duplicates.append(info)
        else:
            seen[data_hash] = info
            unique.append(info)
    return unique, duplicates


def load_brief(folder: Path) -> dict:
    for candidate in ("brief.json", "object.json", "spec.json"):
        p = folder / candidate
        if p.is_file():
            with open(p, encoding="utf-8") as fh:
                return json.load(fh)
    return {}


def pick_hero(unique, brief, folder: Path):
    hero_key = brief.get("hero_image") or brief.get("hero")
    if hero_key:
        want = Path(str(hero_key)).name.lower()
        for u in unique:
            if u["name"].lower() == want or Path(u["path"]).name.lower() == want:
                return u, "brief.hero_image"
        # hero may exist but was deduped / not an image ext; fall through
    if not unique:
        return None, "none"
    best = max(unique, key=lambda u: (u["pixels"], u["bytes"]))
    return best, "largest picture heuristic"


def convert_to_png(src: Path, dst: Path) -> bool:
    """Convert with Pillow if available; else copy when already PNG/JPEG."""
    try:
        from PIL import Image
        with Image.open(src) as im:
            im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB").save(dst, "PNG")
        return True
    except Exception:
        pass
    fmt = sniff_format(src.read_bytes()[:64])
    if fmt in ("png", "jpeg"):
        shutil.copy2(src, dst)
        return True
    return False


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main() -> int:
    ap = argparse.ArgumentParser(description="Generic object-folder -> GLB pipeline")
    ap.add_argument("folder", help="folder with pictures (+ optional brief.json)")
    ap.add_argument("--name", default=None, help="override brief/folder name")
    ap.add_argument("--height", type=float, default=None)
    ap.add_argument("--size", type=float, default=None)
    ap.add_argument("--hero", default=None, help="hero image filename/path (overrides brief)")
    ap.add_argument("--out-root", default=None, help="staging root (default SANDBOX/renders/object_runs)")
    ap.add_argument("--skip-board", action="store_true")
    ap.add_argument("--skip-chain", action="store_true", help="stage + board only")
    ap.add_argument("--dry-run", action="store_true", help="alias for --skip-chain")
    args = ap.parse_args()

    folder = Path(args.folder).expanduser().resolve()
    if not folder.is_dir():
        print(f"error: folder not found: {folder}", file=sys.stderr)
        return 2

    brief = load_brief(folder)
    name = args.name or brief.get("name") or slugify(folder.name)
    height = args.height if args.height is not None else brief.get("height_m", brief.get("height"))
    size = args.size if args.size is not None else brief.get("size_m", brief.get("size"))
    if height:
        height = float(height)
    if size:
        size = float(size)
    if args.hero:
        brief = dict(brief)
        brief["hero_image"] = args.hero

    unique, duplicates = scan_folder(folder)
    if not unique:
        print(f"error: no images found in {folder}", file=sys.stderr)
        return 2
    hero, hero_how = pick_hero(unique, brief, folder)

    out_root = Path(args.out_root) if args.out_root else SANDBOX / "renders" / "object_runs"
    run_dir = out_root / name
    refs_dir = run_dir / "refs"
    refs_dir.mkdir(parents=True, exist_ok=True)

    converted = []
    hero_png = None
    for i, u in enumerate(unique, start=1):
        stem = re.sub(r"[^\w\-]+", "_", Path(u["name"]).stem)[:60]
        dst = refs_dir / f"{i:03d}_{stem}.png"
        ok = convert_to_png(Path(u["path"]), dst)
        entry = dict(u)
        entry["staged_png"] = str(dst) if ok else None
        converted.append(entry)
        if hero is not None and u["sha256"] == hero["sha256"]:
            hero_png = dst if ok else None

    board_path = run_dir / f"{name}.pur"
    preview_path = run_dir / f"{name}.preview.jpg"
    board_ok = False
    if not args.skip_board:
        # Use the wrapper: it selects the pureref venv (pywinauto) correctly.
        wrapper = SANDBOX / "tools" / "build_ref_board.ps1"
        cmd = ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(wrapper),
               "-Source", str(refs_dir), "-Out", str(board_path),
               "-Title", f"{name} - refs", "-Preview"]
        proc = subprocess.run(cmd, cwd=str(SANDBOX), capture_output=True, text=True)
        board_ok = board_path.is_file()
        if proc.returncode != 0 or not board_ok:
            print(f"warning: board build failed (continuing):\n{proc.stdout}\n{proc.stderr}",
                  file=sys.stderr)

    chain_exit = None
    glb_expected = SANDBOX / "godot" / "assets" / "models" / f"{name}.glb"
    if not args.skip_chain and not args.dry_run:
        if hero_png is None or not Path(hero_png).is_file():
            print("error: hero image could not be staged as PNG", file=sys.stderr)
            return 3
        chain = SANDBOX / "tools" / "asset_chain.ps1"
        ps_args = ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(chain),
                   "-Image", str(hero_png), "-Name", name]
        if height:
            ps_args += ["-Height", str(height)]
        elif size:
            ps_args += ["-Size", str(size)]
        for flag, key in (("-Category", "category"), ("-Pipeline", "pipeline"),
                          ("-Remesh", "remesh"), ("-Tris", "tris"),
                          ("-ColTris", "col_tris"), ("-TextureSize", "texture_size"),
                          ("-TextureSteps", "texture_steps"), ("-TimeoutSec", "timeout_sec")):
            if brief.get(key) is not None:
                ps_args += [flag, str(brief[key])]
        if brief.get("no_texture"):
            ps_args += ["-NoTexture"]
        print("running:", " ".join(ps_args))
        chain_exit = subprocess.run(ps_args, cwd=str(SANDBOX)).returncode

    summary = {
        "name": name,
        "folder": str(folder),
        "brief_found": bool(brief),
        "images_found": len(unique) + len(duplicates),
        "images_unique": len(unique),
        "duplicates_removed": len(duplicates),
        "hero_image": hero["path"] if hero else None,
        "hero_how": hero_how,
        "hero_png": str(hero_png) if hero_png else None,
        "height_m": height,
        "size_m": size,
        "run_dir": str(run_dir),
        "refs_dir": str(refs_dir),
        "board": str(board_path) if board_ok else None,
        "preview": str(preview_path) if preview_path.is_file() else None,
        "chain_exit": chain_exit,
        "glb_expected": str(glb_expected),
        "glb_exists": glb_expected.is_file(),
        "description": brief.get("description"),
        "must_keep": brief.get("must_keep"),
        "avoid": brief.get("avoid"),
        "images": converted,
    }
    with open(run_dir / "run_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    if brief:
        with open(run_dir / "brief_resolved.json", "w", encoding="utf-8") as fh:
            json.dump(brief, fh, indent=2)
    print("OBJECT_RUN_JSON " + json.dumps(summary))
    return 0 if (chain_exit in (None, 0)) else (chain_exit or 1)


if __name__ == "__main__":
    raise SystemExit(main())
