"""Draws the PF Fireworks launcher icon and TV banner (rendered at 4x, then downsampled)."""
import math, random, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

RES = Path(sys.argv[1])
F = "/usr/share/fonts/opentype/inter/"
NIGHT = (11, 12, 17)
INK = (244, 241, 234)
GOLD = (233, 182, 92)
MUTED = (150, 146, 140)

def burst(draw, cx, cy, r, color, rays=28, width=1, seed=1):
    rnd = random.Random(seed)
    for i in range(rays):
        a = 2 * math.pi * i / rays + rnd.uniform(-0.04, 0.04)
        r0, r1 = r * rnd.uniform(0.35, 0.5), r * rnd.uniform(0.82, 1.0)
        for t in range(6):  # fading dotted ray
            f = r0 + (r1 - r0) * t / 5
            alpha = int(255 * (0.25 + 0.75 * t / 5))
            x, y = cx + f * math.cos(a), cy + f * math.sin(a)
            s = width * (0.6 + 0.4 * t / 5)
            draw.ellipse([x - s, y - s, x + s, y + s], fill=color + (alpha,))

def icon(size):
    S = size * 4
    img = Image.new("RGBA", (S, S), NIGHT + (255,))
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    burst(gd, S * 0.5, S * 0.5, S * 0.44, GOLD, rays=36, width=S * 0.007, seed=7)
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(S * 0.004)))
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(F + "InterDisplay-SemiBold.otf", int(S * 0.34))
    box = d.textbbox((0, 0), "PF", font=font)
    w, h = box[2] - box[0], box[3] - box[1]
    d.rectangle([S*0.27, S*0.30, S*0.73, S*0.70], fill=NIGHT + (235,))
    d.text(((S - w) / 2 - box[0], (S - h) / 2 - box[1]), "PF", font=font, fill=INK)
    d.line([S * 0.38, S * 0.69, S * 0.62, S * 0.69], fill=GOLD, width=max(2, int(S * 0.008)))
    return img.resize((size, size), Image.LANCZOS)

def banner(w=320, h=180):
    W, H = w * 4, h * 4
    img = Image.new("RGBA", (W, H), NIGHT + (255,))
    rnd = random.Random(3)
    d = ImageDraw.Draw(img)
    for _ in range(90):  # faint stars
        x, y, s = rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(1, 3)
        d.ellipse([x - s, y - s, x + s, y + s], fill=(255, 255, 255, rnd.randint(25, 90)))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    burst(ImageDraw.Draw(glow), W * 0.885, H * 0.36, H * 0.27, GOLD, rays=30, width=4, seed=11)
    img.alpha_composite(glow)
    title = ImageFont.truetype(F + "InterDisplay-SemiBold.otf", int(H * 0.19))
    sub = ImageFont.truetype(F + "Inter-Medium.otf", int(H * 0.075))
    x0 = W * 0.09
    d.text((x0, H * 0.33), "PF Fireworks", font=title, fill=INK)
    tb = d.textbbox((x0, H * 0.33), "PF Fireworks", font=title)
    d.line([x0, tb[3] + H * 0.07, x0 + W * 0.10, tb[3] + H * 0.07], fill=GOLD, width=5)
    d.text((x0, tb[3] + H * 0.12), "BY PROCESSOR FREEDOM", font=sub, fill=MUTED, spacing=4)
    return img.resize((w, h), Image.LANCZOS)

for folder, px in {"mipmap-mdpi": 48, "mipmap-hdpi": 72, "mipmap-xhdpi": 96, "mipmap-xxhdpi": 144, "mipmap-xxxhdpi": 192}.items():
    (RES / folder).mkdir(parents=True, exist_ok=True)
    icon(px).convert("RGB").save(RES / folder / "ic_launcher.png")
(RES / "drawable-xhdpi").mkdir(parents=True, exist_ok=True)
banner().convert("RGB").save(RES / "drawable-xhdpi" / "banner.png")
icon(512).convert("RGB").save(Path(__file__).with_name("play_store_icon_512.png"))
print("icons done")
