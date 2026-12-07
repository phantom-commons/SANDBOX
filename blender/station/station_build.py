"""Build the metro station platform that sits outside the vagon windows.

Run:  blender -b --factory-startup --python station_build.py
Out:  station_platform.blend  +  godot/assets/models/station_platform.glb

Coordinates match the vagon exactly (Blender Z-up, car along Y), so the GLB can
be instanced at the origin next to the train with no offset.

  x  1.45 .. 5.40   platform            (car body ends at 1.35)
  x -5.00 .. 1.45   track bed           (car wheels at x = +-1.02)
  x  5.40 .. 5.70   tiled back wall
  x -5.30 .. -5.00  tiled far wall
  z  0.00           platform surface, level with the car floor
  z  3.70           station ceiling
"""
import bpy
import math
import os
import sys

from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "vagon"))
import station_textures  # noqa: E402

TEXDIR = os.path.join(HERE, "textures")
GODOT_ASSETS = r"C:/Path/To/SANDBOX\godot\assets\models"

PLAT_EDGE = 1.45
PLAT_BACK = 5.40
CEIL_Z = 3.70
TRACK_FAR = -5.00
BED_TOP = -1.24
RAIL_TOP = -1.10
LEN = 90.0

# --------------------------------------------------------------------------- #
# scene reset
# --------------------------------------------------------------------------- #
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.materials):
    bpy.data.materials.remove(m)

# --------------------------------------------------------------------------- #
# Blender 5.x compatibility
# --------------------------------------------------------------------------- #
def _sock(bsdf, *names):
    for n in names:
        if n in bsdf.inputs:
            return bsdf.inputs[n]
    raise KeyError(names)


def set_autosmooth(mesh, angle_rad):
    if hasattr(mesh, "use_auto_smooth"):
        mesh.use_auto_smooth = True
        mesh.auto_smooth_angle = angle_rad


def set_blend(mat, blended=True):
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND" if blended else "OPAQUE"
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED" if blended else "DITHERED"


# --------------------------------------------------------------------------- #
# textures + materials
# --------------------------------------------------------------------------- #
paths = station_textures.generate(TEXDIR)


def load_img(path, non_color=False):
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
    return img


def textured(name, col_key, rgh_key, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (420, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (100, 0)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-420, 220)
    tex.image = load_img(paths[col_key])
    rgh = nt.nodes.new("ShaderNodeTexImage")
    rgh.location = (-420, -180)
    rgh.image = load_img(paths[rgh_key], non_color=True)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(rgh.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Metallic"].default_value = metallic
    mat.use_backface_culling = False
    return mat


def simple(name, color, rough, metallic=0.0, emit=None, emit_strength=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (300, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (0, 0)
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if emit is not None:
        _sock(bsdf, "Emission Color", "Emission").default_value = (*emit, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


M_WALL = textured("StationWall", "wall_col", "wall_rgh")
M_FLOOR = textured("StationFloor", "floor_col", "floor_rgh")
M_CEIL = textured("StationCeiling", "ceil_col", "ceil_rgh")

M_WHITE = simple("StationWhite", (0.86, 0.87, 0.85), 0.45)
M_BLUE = simple("StationBlue", (0.045, 0.115, 0.26), 0.40)
M_YELLOW = simple("TactileYellow", (0.86, 0.62, 0.045), 0.55)
M_LAMP = simple("StationLamp", (1.0, 0.97, 0.90), 0.30,
                emit=(1.0, 0.96, 0.88), emit_strength=4.0)
M_SIGN = simple("StationSign", (0.94, 0.95, 0.93), 0.35,
                emit=(1.0, 1.0, 0.98), emit_strength=1.4)
M_AD = simple("StationAd", (0.85, 0.88, 0.92), 0.35,
              emit=(0.85, 0.90, 1.0), emit_strength=1.1)
M_STEEL = simple("StationSteel", (0.55, 0.56, 0.58), 0.35, metallic=1.0)
M_CONCRETE = simple("StationConcrete", (0.115, 0.12, 0.13), 0.90)
M_DARK = simple("StationDark", (0.055, 0.058, 0.062), 0.60, metallic=0.3)
M_WOOD = simple("StationWood", (0.24, 0.13, 0.07), 0.55)

# --------------------------------------------------------------------------- #
# primitive helpers
# --------------------------------------------------------------------------- #
def bake(o):
    o.data.transform(o.matrix_world)
    o.matrix_world.identity()


def box(name, dims, loc, rot=(0, 0, 0), mat=None, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        m = o.modifiers.new("Bevel", "BEVEL")
        m.width = bevel
        m.segments = 2
        m.limit_method = "ANGLE"
        m.angle_limit = math.radians(40)
        bpy.ops.object.modifier_apply(modifier=m.name)
    if mat:
        o.data.materials.append(mat)
    bake(o)
    return o


def cyl(name, radius, depth, loc, rot=(0, 0, 0), mat=None, verts=16):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, vertices=verts,
                                        location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    if mat:
        o.data.materials.append(mat)
    bake(o)
    return o


def join(objs, name):
    if not objs:
        return None
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = name
    return o


def finish(o, uv_scale=1.0, smooth_angle=38.0):
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.uv.cube_project(cube_size=uv_scale, correct_aspect=True,
                            scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    set_autosmooth(o.data, math.radians(smooth_angle))
    for p in o.data.polygons:
        p.use_smooth = True
    return o


# --------------------------------------------------------------------------- #
# platform slab + edge markings
# --------------------------------------------------------------------------- #
plat = box("PlatformSlab",
           (PLAT_BACK - PLAT_EDGE, LEN, 1.45),
           ((PLAT_BACK + PLAT_EDGE) * 0.5, 0.0, -0.725), mat=M_FLOOR)
finish(plat, uv_scale=1.5)

trim = []
trim.append(box("edge_line", (0.14, LEN, 0.012),
                (PLAT_EDGE + 0.07, 0.0, 0.006), mat=M_WHITE))
trim.append(box("tactile", (0.30, LEN, 0.016),
                (PLAT_EDGE + 0.50, 0.0, 0.008), mat=M_YELLOW))
finish(join(trim, "PlatformTrim"), uv_scale=1.0)

# --------------------------------------------------------------------------- #
# walls + ceiling
# --------------------------------------------------------------------------- #
walls = []
walls.append(box("back_wall", (0.30, LEN, 5.15),
                 (PLAT_BACK + 0.15, 0.0, 1.275), mat=M_WALL))
walls.append(box("far_wall", (0.30, LEN, 5.15),
                 (TRACK_FAR - 0.15, 0.0, 1.275), mat=M_WALL))
# dark skirting where the wall meets the platform
for sx in (-1, 1):
    x = PLAT_BACK - 0.02 if sx > 0 else TRACK_FAR + 0.02
    walls.append(box("skirting_%d" % sx, (0.04, LEN, 0.14),
                     (x, 0.0, 0.07), mat=M_DARK))
finish(join(walls, "StationWalls"), uv_scale=1.2)

ceil = box("StationCeiling",
           (PLAT_BACK + 0.30 - (TRACK_FAR - 0.30), LEN, 0.20),
           ((PLAT_BACK + TRACK_FAR) * 0.5, 0.0, CEIL_Z + 0.10), mat=M_CEIL)
finish(ceil, uv_scale=2.4)

# --------------------------------------------------------------------------- #
# columns along the platform
# --------------------------------------------------------------------------- #
cols = []
y = -42.0
while y <= 42.01:
    cols.append(cyl("column_%d" % int(y * 10), 0.24, CEIL_Z,
                    (3.90, y, CEIL_Z * 0.5), mat=M_WALL, verts=20))
    # capital + base rings
    cols.append(cyl("col_base_%d" % int(y * 10), 0.30, 0.10,
                    (3.90, y, 0.05), mat=M_DARK, verts=20))
    cols.append(cyl("col_cap_%d" % int(y * 10), 0.30, 0.10,
                    (3.90, y, CEIL_Z - 0.05), mat=M_DARK, verts=20))
    y += 7.5
finish(join(cols, "StationColumns"), uv_scale=0.9)

# --------------------------------------------------------------------------- #
# track bed, rails, sleepers
# --------------------------------------------------------------------------- #
bed = box("TrackBed",
          (PLAT_EDGE - TRACK_FAR, LEN, 0.21),
          ((PLAT_EDGE + TRACK_FAR) * 0.5, 0.0, BED_TOP - 0.105), mat=M_CONCRETE)
finish(bed, uv_scale=2.0)

sleepers = []
y = -44.4
while y <= 44.41:
    sleepers.append(box("sleeper_%d" % int(y * 100), (7.4, 0.26, 0.10),
                        (-1.78, y, BED_TOP - 0.05), mat=M_CONCRETE))
    y += 0.80
finish(join(sleepers, "Sleepers"), uv_scale=1.5)

rails = []
for x in (1.02, -1.02, -2.18, -4.22):
    rails.append(box("rail_%d" % int(x * 100), (0.08, LEN, 0.14),
                     (x, 0.0, RAIL_TOP - 0.07), mat=M_STEEL))
finish(join(rails, "Rails"), uv_scale=0.8)

# --------------------------------------------------------------------------- #
# ceiling light strips
# --------------------------------------------------------------------------- #
lamps = []
for sx, x in ((1, 2.75), (-1, -3.95)):
    y = -43.0
    while y <= 43.01:
        lamps.append(box("strip_%d_%d" % (sx, int(y * 10)),
                         (0.42, 5.0, 0.05),
                         (x, y, CEIL_Z - 0.04), mat=M_LAMP))
        y += 6.5
finish(join(lamps, "StationLights"), uv_scale=1.0)

# --------------------------------------------------------------------------- #
# hanging station signs
# --------------------------------------------------------------------------- #
signs = []
y = -37.5
while y <= 37.51:
    signs.append(box("sign_frame_%d" % int(y * 10), (0.10, 1.84, 0.42),
                     (2.90, y, 3.26), mat=M_DARK))
    signs.append(box("sign_panel_%d" % int(y * 10), (0.108, 1.70, 0.30),
                     (2.90, y, 3.26), mat=M_SIGN))
    signs.append(box("sign_band_%d" % int(y * 10), (0.112, 1.70, 0.055),
                     (2.90, y, 3.145), mat=M_BLUE))
    for sy in (-1, 1):
        signs.append(cyl("sign_rod_%d_%d" % (int(y * 10), sy), 0.012, 0.34,
                         (2.90, y + sy * 0.70, 3.62), mat=M_STEEL, verts=8))
    y += 15.0
finish(join(signs, "StationSigns"), uv_scale=1.0)

# --------------------------------------------------------------------------- #
# back-wall advertising panels
# --------------------------------------------------------------------------- #
ads = []
y = -30.0
while y <= 30.01:
    ads.append(box("ad_frame_%d" % int(y * 10), (0.05, 1.52, 1.02),
                   (PLAT_BACK - 0.04, y, 1.72), mat=M_DARK))
    ads.append(box("ad_face_%d" % int(y * 10), (0.06, 1.38, 0.88),
                   (PLAT_BACK - 0.05, y, 1.72), mat=M_AD))
    y += 15.0
finish(join(ads, "StationAds"), uv_scale=1.0)

# --------------------------------------------------------------------------- #
# benches + bins
# --------------------------------------------------------------------------- #
bench = []
y = -37.5
while y <= 37.51:
    bench.append(box("bench_seat_%d" % int(y * 10), (0.50, 1.80, 0.07),
                     (4.95, y, 0.45), mat=M_WOOD))
    bench.append(box("bench_back_%d" % int(y * 10), (0.07, 1.80, 0.46),
                     (5.20, y, 0.70), mat=M_WOOD))
    for sy in (-1, 1):
        bench.append(box("bench_leg_%d_%d" % (int(y * 10), sy),
                         (0.06, 0.06, 0.45),
                         (4.95, y + sy * 0.72, 0.225), mat=M_STEEL))
    y += 15.0
finish(join(bench, "StationBenches"), uv_scale=1.0)

bins = []
y = -30.0
while y <= 30.01:
    bins.append(cyl("bin_%d" % int(y * 10), 0.17, 0.68,
                    (4.95, y, 0.34), mat=M_DARK, verts=16))
    y += 15.0
finish(join(bins, "StationBins"), uv_scale=1.0)

# --------------------------------------------------------------------------- #
# save + export
# --------------------------------------------------------------------------- #
scn = bpy.context.scene
scn.unit_settings.system = "METRIC"
scn.unit_settings.scale_length = 1.0

out_blend = os.path.join(HERE, "station_platform.blend")
bpy.ops.wm.save_as_mainfile(filepath=out_blend)
print("SAVED", out_blend)

os.makedirs(GODOT_ASSETS, exist_ok=True)
bpy.ops.object.select_all(action="DESELECT")
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]

glb = os.path.join(GODOT_ASSETS, "station_platform.glb")
bpy.ops.export_scene.gltf(
    filepath=glb,
    export_format="GLB",
    use_selection=True,
    export_apply=True,
    export_yup=True,
    export_cameras=False,
    export_lights=False,
    export_extras=True,
    export_materials="EXPORT",
    export_image_format="AUTO",
)
print("EXPORTED", glb, os.path.getsize(glb))

tris = 0
for o in meshes:
    o.data.calc_loop_triangles()
    n = len(o.data.loop_triangles)
    tris += n
    print("FINAL|%s|tris=%d" % (o.name, n))
print("TOTAL_TRIS", tris)
