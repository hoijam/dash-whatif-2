"""Rebuild the channel banner text on top of the old banner: python tools/make_banner.py <old.png> <out.png>."""
import sys
from PIL import Image, ImageDraw, ImageFont
src, out = sys.argv[1], sys.argv[2]
old = Image.open(src).convert('RGB')
W, H = old.size
S = 3  # supersample stripes
D, L = (11, 30, 63), (16, 38, 78)
s = 0.2779
# procedural stripes for the text box
box = (520, 540, 1580, 960)
bw, bh = box[2]-box[0], box[3]-box[1]
big = Image.new('RGB', (bw*S, bh*S), D)
px = big.load()
for yy in range(bh*S):
    y = box[1] + yy/S
    for xx in range(bw*S):
        x = box[0] + xx/S
        if (x - 40 + s*y) % 120 < 60.5:
            px[xx, yy] = L
patch = big.resize((bw, bh), Image.LANCZOS)
img = old.copy()
img.paste(patch, box[:2])
d = ImageDraw.Draw(img)
xb = '/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf'
title = ImageFont.truetype(xb, 140)
tag = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-Bold.otf', 50)
x0 = 566
d.text((x0, 582), "DASH", font=title, fill=(255, 255, 255), anchor='ls' if False else None)
# align cap top: measure offset
def put(txt, font, top, fill):
    bb = d.textbbox((0, 0), txt, font=font)
    d.text((x0 - bb[0], top - bb[1]), txt, font=font, fill=fill)
    return d.textbbox((x0 - bb[0], top - bb[1]), txt, font=font)
img.paste(patch, box[:2]); d = ImageDraw.Draw(img)
b1 = put("DASH", title, 582, (255, 255, 255))
b2 = put("VS. PHYSICS", title, 582 + 142, (255, 122, 26))
b3 = put("Extreme what-ifs. Real science. Daily.", tag, 870, (220, 228, 240))
print(b1, b2, b3)
img.save(out, optimize=True)
