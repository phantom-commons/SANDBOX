import bpy, math, os, sys

outdir = r"C:/Path/To/SANDBOX\renders\vagon"
os.makedirs(outdir, exist_ok=True)

scn = bpy.context.scene
scn.render.engine = 'BLENDER_EEVEE'
scn.render.resolution_x = 1280
scn.render.resolution_y = 720
scn.render.film_transparent = False
try:
    scn.eevee.taa_render_samples = 32
except Exception:
    pass

# camera A: existing aisle camera
cam = bpy.data.objects.get("Camera")
cam.data.lens = 18
scn.camera = cam
scn.render.filepath = os.path.join(outdir, "aisle.png")
bpy.ops.render.render(write_still=True)

# camera B: side cutaway from outside, orthographic
cam_data = bpy.data.cameras.new("PreviewCam")
cam_b = bpy.data.objects.new("PreviewCam", cam_data)
scn.collection.objects.link(cam_b)
cam_b.location = (12.0, 14.0, 6.0)
cam_b.rotation_euler = (math.radians(64), 0, math.radians(90))
cam_data.type = 'ORTHO'
cam_data.ortho_scale = 34.0
scn.camera = cam_b
scn.render.filepath = os.path.join(outdir, "side.png")
bpy.ops.render.render(write_still=True)

# camera C: close on seats
cam_b.location = (2.6, 6.2, 1.75)
cam_b.rotation_euler = (math.radians(88), 0, math.radians(115))
cam_data.type = 'PERSP'
cam_data.lens = 24
scn.render.filepath = os.path.join(outdir, "seats.png")
bpy.ops.render.render(write_still=True)
print("DONE_RENDER")
