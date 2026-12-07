"""Stage B: detail geometry, final materials, save + GLB export.

Run: blender -b vagon_stage_a.blend --python vagon_build_b.py
"""
import bpy
import bmesh
import math
import os
import sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vagon_textures  # noqa: E402

TEXDIR = os.path.join(HERE, "textures")
GODOT_ASSETS = r"C:/Path/To/SANDBOX\godot\assets\models"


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
    if hasattr(mat, "shadow_method"):
        mat.shadow_method = "NONE" if blended else "OPAQUE"
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED" if blended else "DITHERED"
    if hasattr(mat, "use_transparent_shadow"):
        mat.use_transparent_shadow = not blended

# --------------------------------------------------------------------------- #
# height correction
#
# The source car is 3.0 m from floor to roof.  The real NS-2012 (see the Metro
# spec sheet in PureRef) is 2.3 m.  Everything above seat height is compressed
# linearly to 2.35 m; the floor-to-seat distance is left alone so the seats and
# the lower wall keep their true proportions instead of being squashed.
# --------------------------------------------------------------------------- #
HEIGHT_LOCK = 0.45
HEIGHT_TARGET = 2.35
HEIGHT_SRC = 3.0
HEIGHT_K = (HEIGHT_TARGET - HEIGHT_LOCK) / (HEIGHT_SRC - HEIGHT_LOCK)
STRETCH = 1.0 / HEIGHT_K


def remap_z(z):
    if z <= HEIGHT_LOCK:
        return z
    return HEIGHT_LOCK + (z - HEIGHT_LOCK) * HEIGHT_K


def stretch_round(o, center_z):
    """Pre-stretch a ring vertically so the global remap leaves it circular."""
    for v in o.data.vertices:
        v.co.z = center_z + (v.co.z - center_z) * STRETCH
    o.data.update()


def apply_height_fix():
    for o in [x for x in bpy.data.objects if x.type == "MESH"]:
        mw = o.matrix_world.copy()
        inv = mw.inverted()
        for v in o.data.vertices:
            w = mw @ v.co
            w.z = remap_z(w.z)
            v.co = inv @ w
        o.data.update()

# --------------------------------------------------------------------------- #
# refresh textures (stage A generated them; stage B overwrites with tweaked set)
# --------------------------------------------------------------------------- #
print("REGENERATING TEXTURES")
vagon_textures.generate(TEXDIR)
for img in bpy.data.images:
    if img.filepath and os.path.exists(bpy.path.abspath(img.filepath)):
        img.reload()
print("TEXTURES RELOADED")

# --------------------------------------------------------------------------- #
# material helpers
# --------------------------------------------------------------------------- #
def principled(mat):
    return next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


glass = bpy.data.materials["Glass"]
b = principled(glass)
b.inputs["Base Color"].default_value = (0.72, 0.78, 0.80, 1.0)
b.inputs["Alpha"].default_value = 0.09
b.inputs["Roughness"].default_value = 0.04
b.inputs["Metallic"].default_value = 0.0
set_blend(glass, True)
if hasattr(glass, "show_transparent_back"):
    glass.show_transparent_back = False
metal = bpy.data.materials["Metal"]
b = principled(metal)
b.inputs["Metallic"].default_value = 1.0


def simple(name, color, rough, metallic=0.0, alpha=1.0, emit=None, emit_strength=0.0):
    mat = bpy.data.materials.get(name)
    if mat is None:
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
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        set_blend(mat, True)
        if hasattr(mat, "show_transparent_back"):
            mat.show_transparent_back = False
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


M_LENS = simple("LampLens", (1.0, 0.96, 0.88), 0.25, 0.0,
                emit=(1.0, 0.93, 0.80), emit_strength=1.0)
M_SIGN = simple("SignGlow", (0.9, 0.55, 0.15), 0.4, 0.0,
                emit=(1.0, 0.55, 0.12), emit_strength=2.2)
M_EXIT = simple("ExitGlow", (0.25, 0.8, 0.45), 0.4, 0.0,
                emit=(0.25, 1.0, 0.45), emit_strength=2.0)
M_RED = simple("RedPaint", (0.42, 0.045, 0.04), 0.45, 0.0)
M_DARK = simple("DarkTrim", (0.055, 0.06, 0.065), 0.6, 0.2)
M_RUBBER = bpy.data.materials["Goma"]
M_METAL = bpy.data.materials["Metal"]

# Plain metal: the textured version stretches badly on cylinders, and the
# rails/poles are all cylinders. Uniform PBR reads much cleaner.
M_METAL = simple("Metal", (0.62, 0.63, 0.635), 0.26, 1.0)

# The door leaves were dark metal; painted panel matches the rest of the car.
PANEL = bpy.data.materials["Pared VAgon"]
side_door = bpy.data.objects["SideDoor"]
side_door.data.materials.clear()
side_door.data.materials.append(PANEL)

# The cornice is painted like the walls.
trim = bpy.data.objects["CeilingTrim"]
trim.data.materials.clear()
trim.data.materials.append(PANEL)

# A whisper of emission on the ceiling: real train ceilings are backlit, and
# without it the roof soffit goes black in Godot's dark ambient.
ceil_mat = bpy.data.materials["Techo.001"]
cb = principled(ceil_mat)
cb.inputs["Emission Color"].default_value = (1.0, 0.97, 0.90, 1.0)
cb.inputs["Emission Strength"].default_value = 0.28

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


def ring(name, major, minor, loc, rot=(0, 0, 0), mat=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor,
                                     major_segments=12, minor_segments=6,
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


def finish(o, uv_scale=0.5, smooth_angle=38.0):
    """Cube-project UVs, shade smooth with autosmooth."""
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.uv.cube_project(cube_size=uv_scale, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    set_autosmooth(o.data, math.radians(smooth_angle))
    for p in o.data.polygons:
        p.use_smooth = True
    return o


# --------------------------------------------------------------------------- #
# ceiling light fixtures
# --------------------------------------------------------------------------- #
lamp_objs = []
for i, y in enumerate([-3.75, -2.15, 2.15, 3.75]):
    housing = box("lamp_housing_%d" % i, (0.62, 1.16, 0.075),
                  (0.0, y, 2.855), mat=M_METAL, bevel=0.012)
    lens = box("lamp_lens_%d" % i, (0.48, 1.02, 0.012),
               (0.0, y, 2.812), mat=M_LENS)
    lamp_objs += [housing, lens]
finish(join(lamp_objs, "CeilingLamps"), uv_scale=0.5)

# --------------------------------------------------------------------------- #
# hanging "next stop" sign above the side doors
# --------------------------------------------------------------------------- #
sign_objs = []
panel = box("sign_panel", (0.86, 0.06, 0.24), (0.0, 0.0, 2.56), mat=M_DARK, bevel=0.008)
sign_objs.append(panel)
for side in (-1, 1):
    sign_objs.append(box("sign_glow_%d" % side, (0.72, 0.004, 0.10),
                         (0.0, side * 0.032, 2.575), mat=M_SIGN))
for side in (-1, 1):
    sign_objs.append(cyl("sign_rod_%d" % side, 0.008, 0.30,
                         (side * 0.30, 0.0, 2.72), mat=M_METAL, verts=8))
finish(join(sign_objs, "CeilingSigns"), uv_scale=0.4)

# --------------------------------------------------------------------------- #
# hanging hand straps along both overhead rails
# --------------------------------------------------------------------------- #
strap_objs = []
ys = [-4.35, -3.15, -1.85, 1.85, 3.15, 4.35]
for side in (-1, 1):
    for i, y in enumerate(ys):
        strap_objs.append(box("strap_%d_%d" % (side, i), (0.035, 0.012, 0.24),
                              (side * 0.40, y, 2.04), mat=M_RUBBER))
        r = ring("strap_ring_%d_%d" % (side, i), 0.075, 0.012,
                 (side * 0.40, y, 1.86), rot=(math.pi / 2, 0, 0), mat=M_METAL)
        stretch_round(r, 1.86)
        strap_objs.append(r)
finish(join(strap_objs, "HangingStraps"), uv_scale=0.3)

# --------------------------------------------------------------------------- #
# grab poles at the side doors
# --------------------------------------------------------------------------- #
pole_objs = []
for sx in (-1, 1):
    for sy in (-1, 1):
        pole_objs.append(cyl("pole_%d_%d" % (sx, sy), 0.019, 2.80,
                             (sx * 0.52, sy * 1.10, 1.50), mat=M_METAL, verts=14))
        pole_objs.append(cyl("pole_cap_%d_%d" % (sx, sy), 0.035, 0.03,
                             (sx * 0.52, sy * 1.10, 2.895), mat=M_METAL, verts=14))
        pole_objs.append(cyl("pole_cap_b_%d_%d" % (sx, sy), 0.035, 0.03,
                             (sx * 0.52, sy * 1.10, 0.115), mat=M_METAL, verts=14))
finish(join(pole_objs, "DoorPoles"), uv_scale=0.4)

# --------------------------------------------------------------------------- #
# door thresholds
# --------------------------------------------------------------------------- #
thr = []
for sx in (-1, 1):
    thr.append(box("threshold_%d" % sx, (0.24, 1.94, 0.014),
                   (sx * 1.10, 0.0, 0.107), mat=M_METAL, bevel=0.004))
finish(join(thr, "DoorThresholds"), uv_scale=0.4)

# --------------------------------------------------------------------------- #
# ceiling vents near the car ends
# --------------------------------------------------------------------------- #
vent_objs = []
for sy in (-1, 1):
    vent_objs.append(box("vent_%d" % sy, (0.72, 0.38, 0.04),
                         (0.0, sy * 4.35, 2.878), mat=M_DARK, bevel=0.006))
    for k in range(5):
        vent_objs.append(box("vent_slat_%d_%d" % (sy, k), (0.62, 0.045, 0.012),
                             (0.0, sy * 4.35 - 0.14 + k * 0.07, 2.858), mat=M_METAL))
finish(join(vent_objs, "CeilingVents"), uv_scale=0.4)

# --------------------------------------------------------------------------- #
# end doors: window, rubber seal, handle, exit sign
# --------------------------------------------------------------------------- #
end_objs = []
for sy in (-1, 1):
    y = sy * 4.965
    end_objs.append(box("enddoor_glass_%d" % sy, (0.46, 0.012, 0.58),
                        (0.0, y, 1.52), mat=glass))
    # rubber seal around the window
    end_objs.append(box("enddoor_seal_t_%d" % sy, (0.50, 0.022, 0.03),
                        (0.0, y, 1.82), mat=M_RUBBER))
    end_objs.append(box("enddoor_seal_b_%d" % sy, (0.50, 0.022, 0.03),
                        (0.0, y, 1.22), mat=M_RUBBER))
    for sx in (-1, 1):
        end_objs.append(box("enddoor_seal_s_%d_%d" % (sy, sx), (0.03, 0.022, 0.62),
                            (sx * 0.235, y, 1.52), mat=M_RUBBER))
    # handle
    end_objs.append(box("enddoor_handle_%d" % sy, (0.11, 0.03, 0.035),
                        (0.38, y + sy * 0.012, 1.02), mat=M_METAL, bevel=0.005))
    # exit sign
    end_objs.append(box("exit_sign_%d" % sy, (0.24, 0.012, 0.07),
                        (0.0, y, 2.16), mat=M_EXIT))
    end_objs.append(box("exit_sign_frame_%d" % sy, (0.27, 0.016, 0.09),
                        (0.0, y + sy * 0.004, 2.16), mat=M_DARK))
finish(join(end_objs, "EndDoorDetails"), uv_scale=0.5)

# --------------------------------------------------------------------------- #
# emergency intercom + small wall hardware
# --------------------------------------------------------------------------- #
misc = []
misc.append(box("intercom", (0.15, 0.10, 0.22), (-1.16, -1.55, 1.42),
                mat=M_RED, bevel=0.006))
misc.append(box("intercom_panel", (0.10, 0.02, 0.08), (-1.08, -1.55, 1.46), mat=M_DARK))
misc.append(cyl("intercom_button", 0.018, 0.02, (-1.075, -1.55, 1.37),
                rot=(0, math.pi / 2, 0), mat=M_METAL, verts=12))
# stop-request button strip on the other wall
misc.append(box("stop_panel", (0.02, 0.30, 0.10), (1.175, 1.55, 1.35), mat=M_DARK))
misc.append(cyl("stop_button", 0.022, 0.02, (1.16, 1.55, 1.35),
                rot=(0, math.pi / 2, 0), mat=M_RED, verts=12))
finish(join(misc, "WallHardware"), uv_scale=0.4)

# --------------------------------------------------------------------------- #
# replace the wide overhead plates with slim round rails + hangers
# --------------------------------------------------------------------------- #
old_rails = bpy.data.objects.get("OverheadRails")
if old_rails:
    bpy.data.objects.remove(old_rails, do_unlink=True)

rail_objs = []
for side in (-1, 1):
    rail_objs.append(cyl("rail_%d" % side, 0.028, 9.55, (side * 0.40, 0.0, 2.20),
                         rot=(math.pi / 2, 0, 0), mat=M_METAL, verts=14))
    for y in (-4.75, -1.25, 1.25, 4.75):
        rail_objs.append(cyl("rail_hanger_%d_%d" % (side, int(y * 100)), 0.017, 0.70,
                             (side * 0.40, y, 2.55), mat=M_METAL, verts=10))
finish(join(rail_objs, "OverheadRails"), uv_scale=0.4)

# --------------------------------------------------------------------------- #
# underframe + bogies
#
# The shell stops at floor level, so the car has nothing to sit on.  Only ever
# seen from outside or from the platform, never from the aisle.
# --------------------------------------------------------------------------- #
under = []
under.append(box("skirt", (2.50, 14.60, 0.50), (0.0, 0.0, -0.25),
                 mat=M_DARK, bevel=0.02))
for sy in (-1, 1):
    under.append(box("bogie_%d" % sy, (1.90, 2.70, 0.42),
                     (0.0, sy * 4.60, -0.72), mat=M_DARK, bevel=0.02))
    for sx in (-1, 1):
        for dy in (-0.75, 0.75):
            under.append(cyl("wheel_%d_%d_%d" % (sy, sx, int(dy * 100)),
                             0.34, 0.12,
                             (sx * 1.02, sy * 4.60 + dy, -0.76),
                             rot=(0, math.pi / 2, 0), mat=M_METAL, verts=18))
finish(join(under, "Underframe"), uv_scale=0.5)

# --------------------------------------------------------------------------- #
# close the open ends of the shell
#
# The source shell is an extruded cross-section with no end caps, so from
# outside you look straight into the 2.5 m vestibule beyond the end walls.
# --------------------------------------------------------------------------- #
def hull2d(points):
    """Monotone-chain convex hull in 2D."""
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def cap_end(obj, y_sign, tol=0.40):
    """Close one open end of the shell with a face matching its profile."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    mw = obj.matrix_world.copy()
    target = max((mw @ v.co).y for v in bm.verts) if y_sign > 0 \
        else min((mw @ v.co).y for v in bm.verts)

    pts = []
    for v in bm.verts:
        w = mw @ v.co
        if abs(w.y - target) < tol:
            pts.append((round(w.x, 4), round(w.z, 4)))
    if len(pts) < 3:
        print("CAP_PTS_NONE", y_sign, len(pts))
        bm.free()
        return

    hull = hull2d(pts)
    if len(hull) < 3:
        print("CAP_HULL_NONE", y_sign)
        bm.free()
        return

    verts = [bm.verts.new((x, target, z)) for x, z in hull]
    try:
        f = bm.faces.new(verts)
    except ValueError as e:
        print("CAP_FACE_FAIL", y_sign, e)
        bm.free()
        return
    f.normal_update()
    if f.normal.y * y_sign < 0:
        f.normal_flip()

    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    print("CAP", y_sign, "profile_pts", len(pts), "hull", len(hull), "y", round(target, 3))


cap_end(bpy.data.objects["Shell"], -1)
cap_end(bpy.data.objects["Shell"], 1)

# dark gangway door on each new end so it does not read as a blank wall
gates = []
for sy in (-1, 1):
    y = sy * 7.53
    gates.append(box("gangway_%d" % sy, (0.92, 0.03, 1.92),
                     (0.0, y, 0.98), mat=M_RUBBER))
    for sx in (-1, 1):
        gates.append(box("gangway_win_%d_%d" % (sy, sx), (0.22, 0.036, 0.30),
                         (sx * 0.20, y, 1.55), mat=glass))
finish(join(gates, "EndCaps"), uv_scale=0.6)

# --------------------------------------------------------------------------- #
# final scene tidy
# --------------------------------------------------------------------------- #
for o in bpy.data.objects:
    if o.type == "MESH":
        if not o.data.materials:
            o.data.materials.append(M_METAL)

apply_height_fix()
print("HEIGHT_FIXED k=%.4f ceiling=%.3f roof=%.3f"
      % (HEIGHT_K, remap_z(2.9), remap_z(HEIGHT_SRC)))


# --------------------------------------------------------------------------- #
# pull the door thresholds back to the body line
#
# The source model's door steps stick out to +-1.6 m, which would make the car
# 3.2 m wide (the NS-2012 is 2.6 m).  Anything past the body is compressed so
# the car keeps its real width and clears the platform edge at x = 1.45.
# --------------------------------------------------------------------------- #
def clamp_door_steps(obj, body=1.30, scale=0.15):
    mw = obj.matrix_world.copy()
    inv = mw.inverted()
    n = 0
    for v in obj.data.vertices:
        w = mw @ v.co
        ax = abs(w.x)
        if ax > body:
            w.x = math.copysign(body + (ax - body) * scale, w.x)
            v.co = inv @ w
            n += 1
    obj.data.update()
    print("STEP_CLAMPED", n)


clamp_door_steps(bpy.data.objects["Shell"])

bpy.context.scene.unit_settings.system = "METRIC"
bpy.context.scene.unit_settings.scale_length = 1.0

out_blend = os.path.join(HERE, "vagon_interior.blend")
bpy.ops.wm.save_as_mainfile(filepath=out_blend)
print("SAVED", out_blend)

# --------------------------------------------------------------------------- #
# export GLB for Godot
# --------------------------------------------------------------------------- #
os.makedirs(GODOT_ASSETS, exist_ok=True)
bpy.ops.object.select_all(action="DESELECT")
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]

glb = os.path.join(GODOT_ASSETS, "vagon_interior.glb")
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
