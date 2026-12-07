"""Stage A: clean up the source wagon and give it proper materials.

Run:  blender -b vagon_source.blend --python vagon_build_a.py
Out:  vagon_stage_a.blend  + textures/
"""
import bpy
import bmesh
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vagon_textures  # noqa: E402

TEXDIR = os.path.join(HERE, "textures")


# --------------------------------------------------------------------------- #
# Blender 5.x compatibility (3.2 API used use_auto_smooth / blend_method /
# "Emission"; 4.x+ renamed or removed them)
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
    if hasattr(mat, "shadow_method"):
        mat.shadow_method = "NONE" if blended else "OPAQUE"
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED" if blended else "DITHERED"
    if hasattr(mat, "use_transparent_shadow"):
        mat.use_transparent_shadow = not blended

# --------------------------------------------------------------------------- #
# 1. flatten the parametric kit down to a single car
# --------------------------------------------------------------------------- #
def ensure_linked(obj):
    if obj.name not in bpy.context.view_layer.objects:
        bpy.context.scene.collection.objects.link(obj)
    obj.hide_viewport = False
    obj.hide_set(False)
    obj.hide_render = False
    for coll in obj.users_collection:
        coll.hide_viewport = False


def apply_all_modifiers(obj):
    ensure_linked(obj)
    bpy.context.view_layer.objects.active = obj
    for m in list(obj.modifiers):
        if m.type == "ARRAY":
            m.count = 1
    for m in list(obj.modifiers):
        try:
            bpy.ops.object.modifier_apply(modifier=m.name)
        except RuntimeError as e:
            print("MODFAIL", obj.name, m.name, e)


for o in [x for x in bpy.data.objects if x.type == "MESH"]:
    bpy.ops.object.select_all(action="DESELECT")
    apply_all_modifiers(o)

RENAME = {
    "Vagon": "Shell",
    "Pared cabina": "EndWalls",
    "Asiientos": "Seats",
    "Agarraderas asientos": "SeatRails",
    "Pasamanos base": "DoorPole",
    "Pasamanos base.001": "OverheadRails",
    "Marco": "EndDoorFrame",
    "Puerta": "EndDoor",
    "Marco Puerta": "SideDoorFrame",
    "Puerta.": "SideDoor",
    "Marco Ventana": "WindowFrames",
    "Ventana 1": "WindowGlass",
    "Ventana Puertas": "DoorGlass",
    "Crow Molding": "CeilingTrim",
}
for old, new in RENAME.items():
    o = bpy.data.objects.get(old)
    if o:
        o.name = new

# --------------------------------------------------------------------------- #
# 2. clean geometry
# --------------------------------------------------------------------------- #
for o in [x for x in bpy.data.objects if x.type == "MESH"]:
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.0008)
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    set_autosmooth(o.data, math.radians(38))
    for p in o.data.polygons:
        p.use_smooth = True
    # small bevel so hard edges catch light
    if o.name in {"Shell", "EndWalls", "SideDoor", "EndDoor", "WindowFrames"}:
        bev = o.modifiers.new("Bevel", "BEVEL")
        bev.width = 0.006
        bev.segments = 2
        bev.limit_method = "ANGLE"
        bev.angle_limit = math.radians(40)
        bpy.ops.object.modifier_apply(modifier=bev.name)

# --------------------------------------------------------------------------- #
# 3. UVs (cube projection, 1 UV unit per metre-ish)
# --------------------------------------------------------------------------- #
UV_SCALE = {
    "Shell": 2.0, "EndWalls": 2.0, "SideDoor": 2.0, "EndDoor": 2.0,
    "WindowFrames": 1.0, "Seats": 0.6, "SeatRails": 0.5,
    "OverheadRails": 0.5, "DoorPole": 0.5, "CeilingTrim": 1.0,
    "SideDoorFrame": 1.0, "EndDoorFrame": 1.0,
    "WindowGlass": 2.0, "DoorGlass": 2.0,
}
for o in [x for x in bpy.data.objects if x.type == "MESH"]:
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.cube_project(cube_size=UV_SCALE.get(o.name, 1.0),
                            correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")

# --------------------------------------------------------------------------- #
# 4. textures + materials
# --------------------------------------------------------------------------- #
print("GENERATING TEXTURES")
paths = vagon_textures.generate(TEXDIR)
print("TEXTURES DONE", len(paths))


def load_img(path, non_color=False):
    img = bpy.data.images.load(path, check_existing=True)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    return img


def make_mat(name, col_key, rgh_key, metallic=0.0, uv_scale=1.0):
    mat = bpy.data.materials.get(name)
    if mat is None:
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
    if uv_scale != 1.0:
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.location = (-720, 220)
        mapping.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tc.location = (-940, 220)
        nt.links.new(tc.outputs["UV"], mapping.inputs["Vector"])
        nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
        nt.links.new(mapping.outputs["Vector"], rgh.inputs["Vector"])
    mat.use_backface_culling = False
    return mat


make_mat("Pared VAgon", "panel_col", "panel_rgh", 0.15, 1.0)
make_mat("Vagon", "panel_col", "panel_rgh", 0.15, 1.0)
make_mat("Suelo", "floor_col", "floor_rgh", 0.0, 1.0)
make_mat("Material", "seat_col", "seat_rgh", 0.0, 1.0)
make_mat("Techo.001", "ceiling_col", "ceiling_rgh", 0.0, 1.0)
make_mat("Metal", "metal_col", "metal_rgh", 1.0, 1.0)

# rubber / glass are simple, untextured PBR
def simple_mat(name, color, rough, metallic=0.0, alpha=1.0, emission=None, strength=0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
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
    if emission:
        _sock(bsdf, "Emission Color", "Emission").default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = strength
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        set_blend(mat, True)
        if hasattr(mat, "show_transparent_back"):
            mat.show_transparent_back = False
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


simple_mat("Goma", (0.035, 0.037, 0.040), 0.85)
glass = simple_mat("Glass", (0.10, 0.14, 0.16), 0.05, 0.0, alpha=0.45)
set_blend(glass, True)
if hasattr(glass, "show_transparent_back"):
    glass.show_transparent_back = False

# make sure every mesh has a material (DoorPole had none)
metal = bpy.data.materials["Metal"]
for o in [x for x in bpy.data.objects if x.type == "MESH"]:
    if not o.data.materials:
        o.data.materials.append(metal)

# --------------------------------------------------------------------------- #
# 5. centre the car on the origin (floor level, middle of the car)
# --------------------------------------------------------------------------- #
for o in [x for x in bpy.data.objects if x.type == "MESH"]:
    o.location.y -= 7.0

# drop the helper objects from the original scene
for o in list(bpy.data.objects):
    if o.type in {"LIGHT", "CAMERA"}:
        bpy.data.objects.remove(o, do_unlink=True)

scn = bpy.context.scene
scn.unit_settings.system = "METRIC"
scn.unit_settings.scale_length = 1.0

out_blend = os.path.join(HERE, "vagon_stage_a.blend")
bpy.ops.wm.save_as_mainfile(filepath=out_blend)
print("SAVED", out_blend)

tris = 0
for o in bpy.data.objects:
    if o.type == "MESH":
        o.data.calc_loop_triangles()
        tris += len(o.data.loop_triangles)
        print("FINAL|%s|tris=%d|verts=%d" % (o.name, len(o.data.loop_triangles), len(o.data.vertices)))
print("TOTAL_TRIS", tris)
