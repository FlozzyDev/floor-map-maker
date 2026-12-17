"""Close-up of a picture with a coordinate grid: grid_view.py <image> <out.png> <step> [x1 y1 x2 y2]"""
import sys
from PIL import Image, ImageDraw, ImageFont

src, out, step = sys.argv[1], sys.argv[2], int(sys.argv[3])
box = [int(v) for v in sys.argv[4:8]] if len(sys.argv) > 7 else None
im = Image.open(src).convert("RGBA")
bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im); im = bg.convert("RGB")
if box:
    im = im.crop(box)
x0, y0 = (box[0], box[1]) if box else (0, 0)
k = 1800 / max(im.size)
im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
d = ImageDraw.Draw(im, "RGBA")
try:
    font = ImageFont.truetype("arial.ttf", 15)
except OSError:
    font = ImageFont.load_default(size=15)
x = (x0 // step + 1) * step
while (x - x0) * k < im.width:
    px = (x - x0) * k
    d.line([(px, 0), (px, im.height)], fill=(255, 0, 0, 110))
    d.text((px + 2, 2), str(x), fill=(220, 0, 0), font=font); d.text((px + 2, im.height - 18), str(x), fill=(220, 0, 0), font=font)
    x += step
y = (y0 // step + 1) * step
while (y - y0) * k < im.height:
    py = (y - y0) * k
    d.line([(0, py), (im.width, py)], fill=(0, 0, 255, 110))
    d.text((2, py + 1), str(y), fill=(0, 0, 220), font=font); d.text((im.width - 34, py + 1), str(y), fill=(0, 0, 220), font=font)
    y += step
im.save(out)
print(im.size, round(k, 2))
