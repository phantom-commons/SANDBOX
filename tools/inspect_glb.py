import bpy
import os
import sys

argv = sys.argv
argv = argv[argv.index("--") + 1:] if "--" in argv else []
default = os.path.join(os.path.dirname(__file__), "..", "examples", "pilot", "Pilot.glb")
path = argv[0] if argv else default

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=path)

print("OBJECTS", len(bpy.data.objects))
for obj in bpy.data.objects:
    if obj.type == "MESH":
        me = obj.data
        print("MESH", obj.name, "verts", len(me.vertices), "faces", len(me.polygons),
              "materials", [m.name if m else None for m in me.materials],
              "uv_layers", len(me.uv_layers),
              "dimensions", tuple(round(v, 3) for v in obj.dimensions),
              "location", tuple(round(v, 3) for v in obj.location))
    elif obj.type == "ARMATURE":
        print("ARMATURE", obj.name)
    else:
        print("OTHER", obj.name, obj.type)

print("MATERIALS", [(m.name, m.use_nodes, m.node_tree is not None) for m in bpy.data.materials])
for m in bpy.data.materials:
    if m.use_nodes and m.node_tree:
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image:
                print("TEX", m.name, n.image.name, n.image.size[:])