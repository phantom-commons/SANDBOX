"""Bake high-poly detail (normal/AO) onto the retextured Space Explorer low-poly.

Opens the retrofit blend, imports the high-poly, bakes selected-to-active into a
new image, adds the normal map to the materials, and exports a new GLB.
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
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    return objs[0]


def bake_target(obj, img, bake_type, margin=32):
    # temporary emission material with the bake image
    old_slots = list(obj.data.materials)
    mat = bpy.data.materials.new("BakeTarget")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    obj.data.materials.clear()
    obj.data.materials.append(mat)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type=bake_type, margin=margin, use_clear=True)
    return old_slots


def add_normal_to_materials(obj, img):
    img.colorspace_settings.name = "Non-Color"
    for mat in obj.data.materials:
        if mat is None or not mat.use_nodes:
            continue
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        if bsdf is None:
            continue
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.space = "TANGENT"
        nt.links.new(tex.outputs["Color"], nmap.inputs["Color"])
        # replace any existing normal link
        if bsdf.inputs["Normal"].is_linked:
            nt.links.remove(bsdf.inputs["Normal"].links[0])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--blend", required=True)
    p.add_argument("--high-poly", required=True)
    p.add_argument("--out-glb", required=True)
    p.add_argument("--out-blend", required=True)
    p.add_argument("--normal-png", required=True)
    p.add_argument("--size", type=int, default=2048)
    p.add_argument("--margin", type=int, default=32)
    args = p.parse_args(argv)

    open_blend(args.blend)
    obj = bpy.context.view_layer.objects.active
    if obj is None or obj.type != "MESH":
        objs = [o for o in bpy.data.objects if o.type == "MESH"]
        if not objs:
            raise SystemExit("no mesh")
        obj = objs[0]

    high = import_highpoly(args.high_poly)
    obj.name = "SpaceExplorer_Retex"
    high.name = "SpaceExplorer_HighPoly"

    img = bpy.data.images.new("BakeNormal", args.size, args.size, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"

    old_slots = bake_target(obj, img, "NORMAL", args.margin)
    os.makedirs(os.path.dirname(args.normal_png) or ".", exist_ok=True)
    img.filepath_raw = args.normal_png
    img.file_format = "PNG"
    img.save()
    print("SAVED_NORMAL", args.normal_png, tuple(img.size))

    # restore materials and plug the normal map into each
    obj.data.materials.clear()
    for m in old_slots:
        obj.data.materials.append(m)
    add_normal_to_materials(obj, img)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.wm.save_as_mainfile(filepath=args.out_blend)
    bpy.ops.export_scene.gltf(
        filepath=args.out_glb,
        use_selection=True,
        export_format="GLB",
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
    )
    print("EXPORTED", args.out_glb)


if __name__ == "__main__":
    main()