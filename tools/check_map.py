"""Draw every seat of a shell map as a dot on the resized plan, to check that no desk was missed."""
import json
import math
import sys

from PIL import Image, ImageDraw

from common import load_style, map_folder, read_plan


def check(folder, style=None):
    m = json.loads((folder / "map.json").read_text(encoding="utf-8"))
    lib = (style or load_style(read_plan(folder))).library()
    if not (folder / "background.png").exists():
        raise SystemExit(f"{folder.name}: no background.png; run build first")
    im = Image.open(folder / "background.png").convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    r = max(5, m["nodeSize"]["single"] // 2)
    seats = 0
    for item in m["items"]:
        if not item["reservable"]:
            continue
        t = lib[item["template"]]
        k = (item.get("size") or m["sizes"][item["template"]])[0] / t["width"]
        a = math.radians(item.get("rotation", 0))
        for ax, ay in t.get("nodeAnchors", [[0, 0]]):
            if item.get("flip"):
                ax = -ax
            x = item["x"] + (ax * math.cos(a) - ay * math.sin(a)) * k
            y = item["y"] + (ax * math.sin(a) + ay * math.cos(a)) * k
            d.ellipse([x - r, y - r, x + r, y + r], fill=(230, 40, 40, 170), outline=(120, 0, 0, 255))
            seats += 1
    im.save(folder / "check.png")
    print(f"{folder.name}: {seats} seats marked in check.png")
    if (folder / "map.png").exists():
        compare(folder)


def compare(folder):
    """check.png and map.png on one sheet."""
    a = Image.open(folder / "check.png").convert("RGB")
    b = Image.open(folder / "map.png").convert("RGB")
    wide = a.width >= a.height
    if wide:
        a = a.resize((1500, int(a.height * 1500 / a.width)))
    else:
        a = a.resize((int(a.width * 1100 / a.height), 1100))
    b = b.resize(a.size)
    sheet = Image.new("RGB", (a.width, a.height * 2 + 10) if wide else (a.width * 2 + 10, a.height), "white")
    sheet.paste(a, (0, 0))
    sheet.paste(b, (0, a.height + 10) if wide else (a.width + 10, 0))
    sheet.save(folder / "compare.png")
    print(f"{folder.name}: picture and map side by side in compare.png")


if __name__ == "__main__":
    for name in sys.argv[1:]:
        check(map_folder(name))
