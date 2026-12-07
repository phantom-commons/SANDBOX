import bpy
o = bpy.data.objects["Shell"]
mw = o.matrix_world
xs = [(mw @ v.co).x for v in o.data.vertices]
print("SHELL|verts=%d|x=%.3f..%.3f|wide=%d" % (len(xs), min(xs), max(xs), len([x for x in xs if abs(x)>1.32])))
