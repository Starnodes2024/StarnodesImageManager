"""Build installer artwork from the app's existing assets (one-off generator)."""
import os
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "sim", "static", "assets")
OUT = os.path.join(ROOT, "installer")

icon = Image.open(os.path.join(ASSETS, "app-icon-512.png")).convert("RGBA")
otter = Image.open(os.path.join(ASSETS, "logo_transparent.png")).convert("RGBA")

# sample the app's brand purple from the icon background
c_top = icon.getpixel((60, 60))[:3]      # darker corner
c_bot = icon.getpixel((450, 450))[:3]    # lighter center-ish
print("brand colors:", c_top, c_bot)

def vgrad(size, top, bottom):
    w, h = size
    base = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / max(h - 1, 1)
        base.putpixel((0, y), tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return base.resize((w, h))

# --- main wizard image (Inno left panel, 164x314) -----------------------------
W, H = 164, 314
wz = vgrad((W, H), tuple(min(255, c + 14) for c in c_top), tuple(max(0, c - 30) for c in c_top))

# soft radial glow behind the otter
glow = Image.new("L", (W, H), 0)
gd = ImageDraw.Draw(glow)
gd.ellipse([W // 2 - 70, H // 2 - 80, W // 2 + 70, H // 2 + 60], fill=90)
glow = glow.filter(ImageFilter.GaussianBlur(40))
wz = Image.composite(Image.new("RGB", (W, H), tuple(min(255, c + 55) for c in c_top)), wz, glow)

# otter, centered, slightly above middle
o = otter.copy()
o.thumbnail((W - 24, H - 40), Image.LANCZOS)
wz = wz.convert("RGBA")
wz.alpha_composite(o, ((W - o.width) // 2, (H - o.height) // 2 - 8))
wz.convert("RGB").save(os.path.join(OUT, "wizard.bmp"))

# --- small wizard image (top-right, 55x55) ------------------------------------
sm = Image.new("RGBA", (55, 55), (0, 0, 0, 0))
i2 = icon.copy()
i2.thumbnail((55, 55), Image.LANCZOS)
sm.alpha_composite(i2, ((55 - i2.width) // 2, (55 - i2.height) // 2))
# Inno shows it on the light wizard header: flatten onto white
flat = Image.new("RGB", (55, 55), (255, 255, 255))
flat.paste(sm, (0, 0), sm)
flat.save(os.path.join(OUT, "wizard-small.bmp"))

# --- app icon for shortcuts / setup exe ---------------------------------------
import shutil
shutil.copyfile(os.path.join(ASSETS, "favicon.ico"), os.path.join(OUT, "sim.ico"))

print("written: wizard.bmp, wizard-small.bmp, sim.ico")
