"""Render four QA views of a normalized .blend with a fixed camera rig.

Usage:
  blender -b --factory-startup --python tools/render_views.py -- \
      --blend blender/imports/TeapotHero.blend --name TeapotHero \
      --outdir renders/teapot/qa_hero --engine workbench
"""

import argparse
import math
import os
import sys

import bpy
from mathutils import Vector


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--blend", default=None)
    p.add_argument("--glb", default=None)
    p.add_argument("--name", required=True)
    p.add_argument("--outdir", required=True)
    p.add_argument("--engine", default="workbench", choices=["workbench", "cycles"])
    p.add_argument("--resolution", type=int, default=512)
    p.add_argument("--views", default="front,threeq,side,back")
    p.add_argument("--smooth", action="store_true")
    return p.parse_args(argv)


def child_meshes(root):
    out = []
    stack = list(root.children)
    while stack:
        obj = stack.pop()
        if obj.type == "MESH":
            out.append(obj)
        stack.extend(obj.children)
    return out


def bounds_of(objects):
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for obj in objects:
        for corner in obj.bound_box:
            world = obj.matrix_world @ Vector(corner)
            for i in range(3):
                lo[i] = min(lo[i], world[i])
                hi[i] = max(hi[i], world[i])
    return lo, hi


def main():
    args = parse_args()
    if args.glb:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=args.glb)
        meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    else:
        bpy.ops.wm.open_mainfile(filepath=args.blend)
        root = bpy.data.objects.get(args.name + "_Root")
        if root is None:
            meshes = [o for o in bpy.data.objects if o.type == "MESH"]
        else:
            meshes = child_meshes(root)
    if not meshes:
        raise SystemExit("no mesh objects found")

    if args.smooth:
        for o in meshes:
            for p in o.data.polygons:
                p.use_smooth = True
            o.data.update()
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
            bpy.ops.object.mode_set(mode="OBJECT")

    lo, hi = bounds_of(meshes)
    center = (lo + hi) / 2.0
    size = max(hi - lo)
    if size <= 0:
        raise SystemExit("zero-size object")

    os.makedirs(args.outdir, exist_ok=True)
    scene = bpy.context.scene
    scene.render.resolution_x = args.resolution
    scene.render.resolution_y = args.resolution
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False

    # World / background
    world = scene.world or bpy.data.worlds.new("QAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.22, 0.22, 0.24, 1.0)
        bg.inputs[1].default_value = 1.0

    # Camera
    cam_data = bpy.data.cameras.new("QACam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = size * 1.45
    cam = bpy.data.objects.new("QACam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    empty = bpy.data.objects.new("QAEmpty", None)
    scene.collection.objects.link(empty)
    empty.location = center
    con = cam.constraints.new("TRACK_TO")
    con.target = empty
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"

    # Lighting
    if args.engine == "cycles":
        scene.render.engine = "CYCLES"
        scene.cycles.samples = 32
        scene.cycles.use_denoising = True
        scene.cycles.device = "CPU"
        sun_data = bpy.data.lights.new("QASun", "SUN")
        sun_data.energy = 3.0
        sun = bpy.data.objects.new("QASun", sun_data)
        scene.collection.objects.link(sun)
        sun.rotation_euler = (math.radians(35), math.radians(20), math.radians(30))
        area_data = bpy.data.lights.new("QAArea", "AREA")
        area_data.energy = 200.0
        area_data.size = max(size, 0.5) * 2.0
        area = bpy.data.objects.new("QAArea", area_data)
        scene.collection.objects.link(area)
        area.location = center + Vector((1.5, -2.0, 2.5)).normalized() * size * 3.0
        area.rotation_euler = (math.radians(35), math.radians(15), math.radians(-30))
    else:
        scene.render.engine = "BLENDER_WORKBENCH"
        scene.display.shading.light = "STUDIO"
        scene.display.shading.color_type = "SINGLE"
        scene.display.shading.single_color = (0.8, 0.8, 0.8)
        scene.display.shading.studiolight_rotate_z = math.radians(20)
        scene.display.shading.show_shadows = True
        scene.display.shading.show_cavity = True
        scene.display.shading.cavity_type = "BOTH"
        scene.display.shading.curvature_ridge_factor = 1.5
        scene.display.shading.curvature_valley_factor = 1.5
        scene.display.shading.background_type = "WORLD"
        scene.display.shading.background_color = (0.18, 0.18, 0.18)

    views = {
        "front": (0.0, -1.0, 0.12),
        "threeq": (0.85, -1.0, 0.55),
        "side": (1.0, 0.0, 0.12),
        "back": (0.0, 1.0, 0.12),
    }
    for view in args.views.split(","):
        view = view.strip()
        if view not in views:
            raise SystemExit(f"unknown view: {view}")
        direction = Vector(views[view]).normalized()
        cam.location = center + direction * size * 4.0
        scene.render.filepath = os.path.join(args.outdir, f"{args.name}_{view}.png")
        bpy.ops.render.render(write_still=True)
        print("RENDERED", scene.render.filepath)


if __name__ == "__main__":
    main()