import bpy
import sys
import os

argv = sys.argv
argv = argv[argv.index("--") + 1:] if "--" in argv else []
high = argv[0]
low_glb = argv[1]
blend = argv[2]
target_faces = 30000

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=high)
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
if not meshes:
    raise SystemExit("no mesh")
obj = meshes[0]
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
me = obj.data
print("BEFORE", len(me.vertices), len(me.polygons))

ratio = max(0.001, min(1.0, target_faces / max(1, len(me.polygons))))
mod = obj.modifiers.new("Decimate", "DECIMATE")
mod.decimate_type = "COLLAPSE"
mod.ratio = ratio
bpy.ops.object.modifier_apply(modifier=mod.name)

bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
try:
    bpy.ops.mesh.remove_doubles(threshold=1e-5)
except Exception as exc:
    print("merge skipped", exc)
bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode="OBJECT")

mat = bpy.data.materials.get("Pilot_White") or bpy.data.materials.new("Pilot_White")
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.82, 0.78, 0.70, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.55
mat.diffuse_color = (0.82, 0.78, 0.70, 1.0)
obj.data.materials.clear()
obj.data.materials.append(mat)

os.makedirs(os.path.dirname(low_glb), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=low_glb, export_format="GLB", use_selection=True)
bpy.ops.wm.save_as_mainfile(filepath=blend)
print("AFTER", len(obj.data.vertices), len(obj.data.polygons), "ratio", ratio)