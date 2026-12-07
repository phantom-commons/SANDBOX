from PIL import Image, ImageDraw, ImageFilter, ImageFont
import argparse
import os

W, H = 1600, 1000
CREAM = (245, 237, 222)
INK = (48, 34, 32)
MUTED = (110, 92, 82)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", nargs=2, required=True, help="front render, three-quarter render")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="PILOT")
    ap.add_argument("--subtitle", default="Modly TRELLIS.2 · image-to-3D · white/orange pilot")
    args = ap.parse_args()

    bg = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(bg)
    for y in range(H):
        t = y / max(1, H - 1)
        c = tuple(int(CREAM[i] + (232 - CREAM[i]) * t) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)

    try:
        font_title = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 64)
        font_sub = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 28)
        font_label = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 34)
        font_small = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 22)
    except Exception:
        font_title = font_sub = font_label = font_small = ImageFont.load_default()

    d.text((110, 62), args.title, font=font_title, fill=INK)
    d.text((114, 142), args.subtitle, font=font_sub, fill=MUTED)

    items = [
        (args.images[0], "CONCEPT", "white/orange pilot"),
        (args.images[1], "LOW-POLY 3D", "Modly TRELLIS.2 · ~30k faces"),
    ]

    for i, (rel, label, sub) in enumerate(items):
        src = Image.open(rel).convert("RGB")
        corners = [src.getpixel(p) for p in [(0, 0), (src.width - 1, 0),
                                           (0, src.height - 1), (src.width - 1, src.height - 1)]]
        bgcol = tuple(sum(c[j] for c in corners) // 4 for j in range(3))
        diff = Image.new("RGB", src.size, bgcol)
        from PIL import ImageChops
        mask = ImageChops.difference(src, diff).convert("L").point(lambda v: 255 if v > 10 else 0)
        bbox = mask.getbbox()
        if bbox is None:
            continue
        pad = 12
        box = (max(0, bbox[0] - pad), max(0, bbox[1] - pad),
               min(src.width, bbox[2] + pad), min(src.height, bbox[3] + pad))
        crop = src.crop(box)
        m = mask.crop(box)
        target_h = 680
        scale = target_h / crop.height
        new_size = (max(1, int(crop.width * scale)), target_h)
        crop = crop.resize(new_size, Image.LANCZOS)
        m = m.resize(new_size, Image.LANCZOS)
        m_char = m.filter(ImageFilter.MaxFilter(5))
        cw, ch = new_size
        panel_x = 150 + i * 700
        panel_cx = panel_x + 310
        x = int(panel_cx - cw / 2)

        # soft drop shadow behind the figure
        drop = m.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(8))
        di = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        di.paste((45, 32, 28, 95), (0, 0), drop)
        bg.paste(di, (x + 8, 208), di)

        # ground shadow
        shadow = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow)
        sw = int(cw * 0.72)
        sh = int(ch * 0.18)
        sd.ellipse([cw / 2 - sw / 2, ch - sh * 0.50, cw / 2 + sw / 2, ch + sh * 0.50],
                   fill=(70, 50, 38, 140))
        shadow = shadow.filter(ImageFilter.GaussianBlur(24))
        bg.paste(shadow, (x, 190 + target_h - int(ch * 0.04)), shadow)

        # contour around the full silhouette
        outline = m.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(0.8))
        oi = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        oi.paste((35, 25, 42, 255), (0, 0), outline)
        bg.paste(oi, (x, 190), oi)

        rgba = crop.convert("RGBA")
        rgba.putalpha(m_char)
        bg.paste(rgba, (x, 190), rgba)

        tw = d.textlength(label, font=font_label)
        d.text((panel_cx - tw / 2, 842), label, font=font_label, fill=INK)
        sw2 = d.textlength(sub, font=font_small)
        d.text((panel_cx - sw2 / 2, 884), sub, font=font_small, fill=MUTED)

    d.text((110, 936), "Body + Helmet are separate nodes · GLB ready for Godot" if False else
           "low-poly image-to-3D · black contour around the full silhouette · soft shadow",
           font=font_small, fill=MUTED)

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    bg.save(args.out)
    print("saved", args.out, bg.size)


if __name__ == "__main__":
    main()