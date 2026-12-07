import bpy
o = bpy.data.objects["Shell"]
mw = o.matrix_world
wide = [(v.index, round((mw @ v.co).x,3), round((mw @ v.co).y,3), round((mw @ v.co).z,3)) for v in o.data.vertices if abs((mw @ v.co).x) > 1.32]
print("WIDE_VERTS", len(wide))
for w in wide[:20]:
    print("V", w)
# near-end vertex x ranges
for target in (-7.506, 7.519):
    xs = [(mw @ v.co).x for v in o.data.vertices if abs((mw @ v.co).y - target) < 0.41]
    if xs:
        print("END %.3f n=%d x=%.3f..%.3f" % (target, len(xs), min(xs), max(xs)))
