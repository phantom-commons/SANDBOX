"""Print a JSON summary of a .glb without any third-party dependency.

Used by asset_chain.ps1 to verify each stage: triangle counts, UVs, textures,
node names (so a missing -col or missing root is caught immediately).

Usage:  python glb_info.py model.glb
"""
from __future__ import annotations

import json
import struct
import sys


def read_glb(path: str) -> dict:
    with open(path, "rb") as fh:
        header = fh.read(12)
        magic, version, _length = struct.unpack("<4sII", header)
        if magic != b"glTF":
            raise SystemExit(f"not a GLB: {path}")
        chunk_len, chunk_type = struct.unpack("<II", fh.read(8))
        if chunk_type != 0x4E4F534A:  # 'JSON'
            raise SystemExit(f"first chunk is not JSON: {path}")
        return json.loads(fh.read(chunk_len))


def summarize(path: str) -> dict:
    g = read_glb(path)
    acc = g.get("accessors", [])

    prims = []
    for mesh in g.get("meshes", []):
        for prim in mesh.get("primitives", []):
            idx = prim.get("indices")
            tris = acc[idx]["count"] // 3 if idx is not None else 0
            attrs = prim.get("attributes", {})
            pos = acc[attrs["POSITION"]] if "POSITION" in attrs else None
            prims.append({
                "tris": tris,
                "verts": pos["count"] if pos else 0,
                "uv": "TEXCOORD_0" in attrs,
                "material": prim.get("material"),
            })

    # Bounds from the POSITION accessor min/max (glTF requires them).
    lo = [None, None, None]
    hi = [None, None, None]
    for mesh in g.get("meshes", []):
        for prim in mesh.get("primitives", []):
            pos = acc[prim["attributes"]["POSITION"]]
            for axis in range(3):
                a = pos["min"][axis]
                b = pos["max"][axis]
                lo[axis] = a if lo[axis] is None else min(lo[axis], a)
                hi[axis] = b if hi[axis] is None else max(hi[axis], b)

    return {
        "file": path,
        "nodes": [n.get("name") for n in g.get("nodes", [])],
        "meshes": len(g.get("meshes", [])),
        "prims": prims,
        "total_tris": sum(p["tris"] for p in prims),
        "has_col": any(
            (n.get("name") or "").endswith("-col") for n in g.get("nodes", [])
        ),
        "has_root": any(
            (n.get("name") or "").endswith("_Root") for n in g.get("nodes", [])
        ),
        "images": len(g.get("images", [])),
        "textures": len(g.get("textures", [])),
        "materials": [m.get("name") for m in g.get("materials", [])],
        "size_m": (
            [round(hi[i] - lo[i], 4) for i in range(3)]
            if lo[0] is not None
            else None
        ),
        # glTF is Y-up: height is size_m[1] and the base is min[1].
        "min": [round(v, 4) for v in lo] if lo[0] is not None else None,
        "max": [round(v, 4) for v in hi] if lo[0] is not None else None,
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python glb_info.py <model.glb>")
    print(json.dumps(summarize(sys.argv[1]), indent=2))
