"""Extract embedded textures from a GLB to PNG files."""

import os
import sys

import bpy


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    if len(argv) < 2:
        raise SystemExit("usage: extract_textures.py input.glb outdir")
    src, outdir = argv[0], argv[1]
    os.makedirs(outdir, exist_ok=True)
    bpy.ops.import_scene.gltf(filepath=src)
    for n, img in enumerate(bpy.data.images):
        if img.name in ("Render Result", "Viewer Node"):
            continue
        if img.size[0] == 0 or img.size[1] == 0:
            continue
        path = os.path.join(outdir, f"{n:02d}_{img.name.replace('/', '_')}.png")
        img.file_format = "PNG"
        img.filepath_raw = path
        try:
            img.save()
            print("SAVED", path, tuple(img.size))
        except Exception as exc:
            print("ERR", path, exc)


if __name__ == "__main__":
    main()