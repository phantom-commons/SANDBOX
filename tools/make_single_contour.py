from PIL import Image, ImageDraw, ImageFilter, ImageChops, ImageFont
import os
import sys

if len(sys.argv) < 3:
    raise SystemExit("Uso: python make_single_contour.py <entrada.png> <salida.png>")
src_path = sys.argv[1]
out_path = sys.argv[2]
W, H = 1200, 1200
CREAM = (245, 237, 222)
INK = (48, 34, 32)
MUTED = (110, 92, 82)

bg = Image.new("RGB", (W, H), CREAM)
d = ImageDraw.Draw(bg)
for y in range(H):
    t = y / max(1, H - 1)
    c = tuple(int(CREAM[i] + (232 - CREAM[i]) * t) for i in range(3))
    d.line([(0, y), (W, y)], fill=c)

try:
    font_title = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 54)
    font_sub = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 24)
    font_label = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 30)
    font_small = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 20)
except Exception:
    font_title = font_sub = font_label = font_small = ImageFont.load_default()

d.text((90, 62), "LOW-POLY 3D", font=font_title, fill=INK)
d.text((94, 132), "Modly TRELLIS.2 · ~30k faces · clay pass", font=font_sub, fill=MUTED)

src = Image.open(src_path).convert("RGB")
corners = [src.getpixel(p) for p in [(0, 0), (src.width - 1, 0), (0, src.height - 1), (src.width - 1, src.height - 1)]]
bgcol = tuple(sum(c[i] for c in corners) // 4 for i in range(3))
mask = ImageChops.difference(src, Image.new("RGB", src.size, bgcol)).convert("L").point(lambda v: 255 if v > 10 else 0)
bbox = mask.getbbox()
pad = 12
box = (max(0, bbox[0] - pad), max(0, bbox[1] - pad), min(src.width, bbox[2] + pad), min(src.height, bbox[3] + pad))
crop = src.crop(box)
m = mask.crop(box)
target_h = 800
scale = target_h / crop.height
new_size = (max(1, int(crop.width * scale)), target_h)
crop = crop.resize(new_size, Image.LANCZOS)
m = m.resize(new_size, Image.LANCZOS)
m_char = m.filter(ImageFilter.MaxFilter(5))
cw, ch = new_size
panel_cx = W // 2
x = int(panel_cx - cw / 2)

drop = m.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(8))
di = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
di.paste((45, 32, 28, 95), (0, 0), drop)
bg.paste(di, (x + 8, 220), di)

shadow = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
sd = ImageDraw.Draw(shadow)
sw = int(cw * 0.72)
sh = int(ch * 0.18)
sd.ellipse([cw / 2 - sw / 2, ch - sh * 0.50, cw / 2 + sw / 2, ch + sh * 0.50], fill=(70, 50, 38, 140))
shadow = shadow.filter(ImageFilter.GaussianBlur(24))
bg.paste(shadow, (x, 210 + target_h - int(ch * 0.04)), shadow)

outline = m.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(0.8))
oi = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
oi.paste((35, 25, 42, 255), (0, 0), outline)
bg.paste(oi, (x, 210), oi)

rgba = crop.convert("RGBA")
rgba.putalpha(m_char)
bg.paste(rgba, (x, 210), rgba)

tw = d.textlength("LOW-POLY 3D", font=font_label)
d.text((panel_cx - tw / 2, 1050), "LOW-POLY 3D", font=font_label, fill=INK)
sw2 = d.textlength("geometry-only pass · texture next", font=font_small)
d.text((panel_cx - sw2 / 2, 1092), "geometry-only pass · texture next", font=font_small, fill=MUTED)

os.makedirs(os.path.dirname(out_path), exist_ok=True)
bg.save(out_path)
print("saved", out_path, bg.size)