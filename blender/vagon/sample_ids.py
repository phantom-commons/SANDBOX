import bpy, numpy as np
img = bpy.data.images.load(r"C:/Path/To/SANDBOX\renders\vagon\blender_ids.png")
w, h = img.size
px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
colormap = {
"CeilingLamps": (0.000,0.000,0.000), "CeilingSigns": (0.145,0.357,0.208), "CeilingTrim": (0.290,0.714,0.416),
"CeilingVents": (0.435,0.071,0.624), "DoorGlass": (0.580,0.427,0.831), "DoorPole": (0.725,0.784,0.039),
"DoorPoles": (0.871,0.141,0.247), "DoorThresholds": (0.016,0.498,0.455), "EndDoor": (0.161,0.855,0.663),
"EndDoorDetails": (0.306,0.212,0.871), "EndDoorFrame": (0.451,0.569,0.078), "EndWalls": (0.596,0.925,0.286),
"HangingStraps": (0.741,0.282,0.494), "OverheadRails": (0.886,0.639,0.702), "SeatRails": (0.031,0.996,0.910),
"Seats": (0.176,0.353,0.118), "Shell": (0.322,0.710,0.325), "SideDoor": (0.467,0.067,0.533),
"SideDoorFrame": (0.612,0.424,0.741), "WallHardware": (0.757,0.780,0.949), "WindowFrames": (0.902,0.137,0.157),
"WindowGlass": (0.047,0.494,0.365)}
for (sx, sy) in [(300,120),(200,80),(500,150),(150,60),(700,200),(1000,100),(640,60)]:
    # PNG pixels are bottom-up; render y is top-down
    y = h - 1 - sy
    c = px[y, sx, :3]
    best = min(colormap.items(), key=lambda kv: sum((kv[1][i]-c[i])**2 for i in range(3)))
    d = sum((best[1][i]-c[i])**2 for i in range(3)) ** 0.5
    print("SAMPLE|%d,%d|rgb=%.3f,%.3f,%.3f|best=%s|err=%.3f" % (sx, sy, c[0], c[1], c[2], best[0], d))
