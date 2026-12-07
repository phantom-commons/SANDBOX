import bpy, math
from mathutils import Vector

scn = bpy.context.scene
cd = bpy.data.cameras.new("RC"); cam = bpy.data.objects.new("RC", cd)
scn.collection.objects.link(cam); scn.camera = cam
cd.angle = math.radians(75)

pos = Vector((1.0, -4.0, 2.15))
fwd = Vector((-0.3664, 0.9069, -0.2079)).normalized()
right = fwd.cross(Vector((0, 0, 1))).normalized()
up = right.cross(fwd).normalized()
dg = bpy.context.evaluated_depsgraph_get()

# pixel -> camera space (godot fov 75 vertical, aspect 16:9)
def ray(px, py):
    un = (px / 640.0 - 1.0)
    vn = 1.0 - 2.0 * (py / 720.0)
    x = un * math.tan(math.radians(37.5)) * (1280.0 / 720.0)
    y = vn * math.tan(math.radians(37.5))
    return (fwd + right * x + up * y).normalized()

for px, py in [(200, 120), (400, 140), (600, 170), (150, 220), (900, 120)]:
    d = ray(px, py)
    o = pos.copy()
    hits = []
    for _ in range(4):
        hit, loc, nrm, idx, obj, mat = scn.ray_cast(dg, o, d)
        if not hit:
            break
        me = obj.data
        mi = me.polygons[idx].material_index if idx < len(me.polygons) else -1
        mname = me.materials[mi].name if 0 <= mi < len(me.materials) else "?"
        uv = None
        if me.uv_layers:
            loop_idx = me.polygons[idx].loop_start
            uv = tuple(round(c, 2) for c in me.uv_layers[0].data[loop_idx].uv)
        hits.append("%s[%s]@%s uv=%s n=%s" % (obj.name, mname, [round(c, 2) for c in loc], uv,
                                             [round(c, 2) for c in nrm]))
        o = loc + d * 0.01
    print("PX|%d,%d|%s" % (px, py, " || ".join(hits)))
