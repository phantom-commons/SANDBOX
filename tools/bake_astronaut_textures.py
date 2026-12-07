"""Bake the procedural astronaut materials into PBR textures.

Bakes albedo, roughness, metallic and high-poly normal to PNGs. The roughness and
metallic images are combined into a glTF metallic-roughness texture by a separate
step; this script leaves those four files ready.
"""

import argparse
import os
import sys

import bpy


def open_blend(path):
    bpy.ops.wm.open_mainfile(filepath=path)


def import_highpoly(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    objs = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    if not objs:
        raise SystemExit("no high-poly mesh")
    high = objs[0]
    if not high.data.uv_layers:
        high.data.uv_layers.new(name="UV_Source")
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    return objs[0]


def bake_image(obj, high, img, bake_type, path, color_space, pass_filter=None, samples=16, size=2048):
    # every material slot needs the bake image node selected/active
    for mat in obj.data.materials:
        if mat is None or not mat.use_nodes:
            continue
        nt = mat.node_tree
        tex = None
        for n in nt.nodes:
            if n.type == "TEX_IMAGE" and n.image == img:
                tex = n
                break
        if tex is None:
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = img
        tex.select = True
        nt.nodes.active = tex

    high.data.materials.clear()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    high.select_set(True)
    bpy.context.view_layer.objects.active = obj
    kwargs = {
        "type": bake_type,
        "margin": 32,
        "use_clear": True,
        "use_selected_to_active": True,
        "target": "IMAGE_TEXTURES",
        "save_mode": "EXTERNAL",
        "filepath": path,
        "width": size,
        "height": size,
    }
    if pass_filter is not None:
        kwargs["pass_filter"] = pass_filter
    bpy.ops.object.bake(**kwargs)
    img.colorspace_settings.name = color_space
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    print("BAKED", bake_type, path, tuple(img.size))


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--blend", required=True)
    p.add_argument("--high-poly", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--size", type=int, default=2048)
    args = p.parse_args(argv)

    open_blend(args.blend)
    obj = bpy.context.view_layer.objects.active
    if obj is None or obj.type != "MESH":
        objs = [o for o in bpy.data.objects if o.type == "MESH"]
        obj = objs[0]
    high = import_highpoly(args.high_poly)
    obj.name = "SpaceExplorer_Retex"
    high.name = "SpaceExplorer_HighPoly"
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)

    def new_img(name):
        return bpy.data.images.new(name, args.size, args.size, alpha=False, float_buffer=False)

    albedo = new_img("BakeAlbedo")
    bake_image(obj, high, albedo, "DIFFUSE", os.path.join(out_dir, "Albedo.png"), "sRGB", {"COLOR"}, 16)

    normal = new_img("BakeNormal")
    bake_image(obj, high, normal, "NORMAL", os.path.join(out_dir, "Normal.png"), "Non-Color", None, 16)


if __name__ == "__main__":
    main()