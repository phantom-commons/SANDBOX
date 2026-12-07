"""
Generate procedural PBR-ish base-color textures for the zombie materials.

Textures are generated with numpy, packed into the .blend and wired into the
Principled BSDF Base Color input, so the glTF exporter embeds them in the GLB.
No external image files are required.

Safe to re-run: existing ZB_tex_* images are replaced.
"""

import bpy
import numpy as np

SIZE = 256
rng = np.random.default_rng(20261128)


def base_color(name):
    mat = bpy.data.materials[name]
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    return bsdf.inputs["Base Color"].default_value[:3] if bsdf else (0.5, 0.5, 0.5)


def pattern(kind, color):
    y, x = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
    u = x / SIZE
    v = y / SIZE
    noise = rng.normal(0, 1, (SIZE, SIZE)).astype(np.float32)

    if kind == "skin":
        mottling = np.sin(u * 38 + np.sin(v * 21) * 2) * np.cos(v * 33) * 0.5 + 0.5
        blotches = (noise > 1.1).astype(np.float32)
        veins = (np.sin(u * 70 + v * 12) > 0.96).astype(np.float32) * 0.35
        shade = 0.82 + 0.22 * mottling - 0.18 * blotches - 0.12 * veins
    elif kind == "fabric":
        weave = (np.sin(u * 100) * np.sin(v * 100)) * 0.5 + 0.5
        dirt = np.sin(u * 17 + v * 9) * np.cos(v * 23) * 0.5 + 0.5
        shade = 0.78 + 0.16 * weave + 0.14 * dirt + 0.05 * noise
    elif kind == "lining":
        weave = (np.sin(u * 80) * np.sin(v * 80)) * 0.5 + 0.5
        shade = 0.8 + 0.25 * weave + 0.08 * noise
    elif kind == "knit":
        ridges = np.sin(u * 90) * np.sin(v * 90) * 0.5 + 0.5
        shade = 0.75 + 0.3 * ridges + 0.06 * noise
    elif kind == "stripe":
        stripes = (np.sin(v * 36) > 0.2).astype(np.float32)
        shade = 0.72 + 0.25 * stripes + 0.06 * noise
    elif kind == "denim":
        weave = (np.sin(u * 120) + np.sin(v * 120)) * 0.25 + 0.5
        shade = 0.8 + 0.14 * weave + 0.05 * noise
    elif kind == "leather":
        grain = (noise > 0.4).astype(np.float32)
        shade = 0.82 + 0.2 * grain + 0.06 * np.sin(u * 50 + v * 30)
    elif kind == "blood":
        clots = np.sin(u * 45 + np.sin(v * 31) * 3) * np.cos(v * 39) * 0.5 + 0.5
        specks = (noise > 1.3).astype(np.float32)
        shade = 0.7 + 0.35 * clots + 0.25 * specks
    else:
        shade = 0.85 + 0.1 * noise

    shade = np.clip(shade, 0.25, 1.25)
    rgb = np.zeros((SIZE, SIZE, 4), dtype=np.float32)
    for channel in range(3):
        rgb[:, :, channel] = np.clip(color[channel] * shade, 0.0, 1.0)
    rgb[:, :, 3] = 1.0
    return rgb


MAPPINGS = {
    "ZB_InfectedSkin": ("skin", None),
    "ZB_Coat": ("fabric", None),
    "ZB_CoatLining": ("lining", None),
    "ZB_Beanie": ("knit", None),
    "ZB_Scarf": ("stripe", None),
    "ZB_Pants": ("denim", None),
    "ZB_Boots": ("leather", None),
    "ZB_Glove": ("leather", None),
    "ZB_Wound": ("blood", None),
    "ZB_DriedBlood": ("blood", None),
    "ZB_EyeSocket": ("leather", None),
    "ZB_Teeth": ("lining", None),
    "ZB_EyeGlow": ("blood", None),
}

for material_name, (kind, override) in MAPPINGS.items():
    mat = bpy.data.materials.get(material_name)
    if mat is None:
        continue
    color = base_color(material_name)
    pixels = pattern(kind, color)

    image_name = "ZB_tex_" + material_name[3:]
    old = bpy.data.images.get(image_name)
    if old is not None:
        bpy.data.images.remove(old)
    image = bpy.data.images.new(image_name, width=SIZE, height=SIZE, alpha=True)
    image.pixels.foreach_set(pixels.ravel())
    image.file_format = "PNG"
    try:
        image.pack()
    except Exception:
        image.filepath_raw = bpy.app.tempdir + image_name + ".png"
        image.save()

    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    texture = nodes.new("ShaderNodeTexImage")
    texture.name = "ZB_Texture"
    texture.image = image
    texture.interpolation = "Linear"
    texture.extension = "REPEAT"
    bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        links.new(texture.outputs["Color"], bsdf.inputs["Base Color"])

    print("[Texture] %s -> %s (%s)" % (material_name, image_name, kind))

print("[Texture] Generated %d packed textures." % len(MAPPINGS))
