"""Build a style's library/index.json, the per-kind catalog pages and catalog.html from its SVG folders.

build_index.py [style folder]   styles/office unless a folder is given.
"""
import json, re, sys
from pathlib import Path

KIT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "styles" / "office"
LIB = KIT / "library"
# the style's own names for its folders and families; anything not listed is titled from its folder name
RULES = json.loads((KIT / "style.json").read_text(encoding="utf-8")).get("index", {})
SPACE_TYPE = RULES.get("space_types", {})
ICON_CATEGORY = RULES.get("icon_categories", {})
FAMILY_NAME = RULES.get("family_names", {})
FIRST = tuple(RULES.get("first", ()))
UNTHEMED = set(RULES.get("unthemed", ()))
SIZE = {}


def size(svg):
    w = re.search(r'<svg[^>]*\bwidth="([\d.]+)"', svg)
    h = re.search(r'<svg[^>]*\bheight="([\d.]+)"', svg)
    if w and h:
        return float(w.group(1)), float(h.group(1))
    vb = re.search(r'viewBox="[\d.\-]+ [\d.\-]+ ([\d.]+) ([\d.]+)"', svg)
    return (float(vb.group(1)), float(vb.group(2))) if vb else (100.0, 100.0)


def title(camel):
    return re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", camel).replace("_", " ").strip().title()


items = []
for f in sorted(list((LIB / "desks").rglob("*.svg")) + list((LIB / "proposed/desks").rglob("*.svg"))):
    variant, folder = re.match(r"([A-Za-z0-9-]+?)_(\w+)_template", f.stem).groups()
    items.append(dict(id=f"{folder}/{variant}", kind="space", category=title(folder), spaceType=SPACE_TYPE.get(folder, folder), family=folder, variant=variant, name=f"{title(variant)} {title(folder)}"))
    items[-1]["file"] = f.relative_to(KIT).as_posix()
for f in sorted(list((LIB / "objects").rglob("*.svg")) + list((LIB / "proposed/objects").rglob("*.svg"))):
    category, family = f.parts[-3], f.parts[-2]
    variant = re.sub(r"^\d+-", "", f.stem)
    items.append(dict(id=f"{family}/{variant}", kind="object", category=title(category), family=family, variant=variant, name=f"{title(family)} ({variant})", file=f.relative_to(KIT).as_posix()))
    prefix = re.match(r"(\d+)-", f.stem)
    if prefix:
        items[-1]["order"] = int(prefix.group(1))
for f in sorted(list((LIB / "icons").rglob("*.svg")) + list((LIB / "proposed/icons").rglob("*.svg"))):
    name = re.sub(r"^icon", "", f.stem)
    items.append(dict(id=f"icon/{name[0].lower() + name[1:]}", kind="icon", category=ICON_CATEGORY.get(f.parts[-2], title(f.parts[-2])), family="icon", variant=name, name=title(name), file=f.relative_to(KIT).as_posix()))

# a redrawn piece replaces the original with the same id
redrawn = {it["id"] for it in items if "/proposed/" in it["file"]}
items = [it for it in items if "/proposed/" in it["file"] or it["id"] not in redrawn]
if len({it["id"] for it in items}) != len(items):
    raise SystemExit("duplicate ids in the library")
items.sort(key=lambda it: it["id"] not in FIRST)
position = {}
for it in items:
    it["familyName"] = FAMILY_NAME.get(it["family"], title(it["family"]))
    key = (it["kind"], it["family"])
    position[key] = position.get(key, 0) + 1
    it.setdefault("order", position[key])

for it in items:
    themed = "themeable" in (KIT / it["file"]).read_text(encoding="utf-8")
    if it["kind"] == "object":
        if themed == (it["id"] in UNTHEMED):
            raise SystemExit(f"{it['id']}: theme classes and the style's index.unthemed list disagree")
        it["themeable"] = themed

toggle = set(json.loads((LIB / "reservable-families.json").read_text(encoding="utf-8"))["families"])
for it in items:
    svg = (KIT / it["file"]).read_text(encoding="utf-8")
    w, h = size(svg)
    w, h = SIZE.get(it["id"], (w, h))
    it.update(width=w, height=h)
    it["proposed"] = "/proposed/" in it["file"]
    it["reservableOption"] = it["kind"] != "icon" and it["family"] in toggle
    seats = re.findall(r'<circle[^>]*id="portrait(?:_\d+)?"[^>]*>', svg)
    if len(seats) > 1:
        raise SystemExit(f"{it['id']} has more than one seat")
    if seats:
        k = w / size(svg)[0]
        it["nodeAnchors"] = [[(float(re.search(r' cx="([\d.]+)"', c).group(1)) - size(svg)[0] / 2) * k,
                              (float(re.search(r' cy="([\d.]+)"', c).group(1)) - size(svg)[1] / 2) * k] for c in seats]

(LIB / "index.json").write_text(json.dumps(items, indent=1), encoding="utf-8")

for kind, label in (("space", "desks-and-spaces"), ("object", "objects"), ("icon", "icons")):
    lines = [f"# {label.replace('-', ' ').title()}", "", "| id | name | category | px | file |", "|---|---|---|---|---|"]
    for it in items:
        if it["kind"] == kind:
            lines.append(f"| `{it['id']}` | {it['name']} | {it['category']} | {it['width']:.0f} x {it['height']:.0f} | {it['file']} |")
    (LIB / f"{label}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

cards = []
for kind in ("space", "object", "icon"):
    cards.append(f"<h2>{kind}</h2><div class=g>")
    for it in items:
        if it["kind"] == kind:
            cards.append(f"<figure><img src='{it['file']}' style='max-width:150px;max-height:110px'><figcaption><b>{it['id']}</b><br>{it['width']:.0f}x{it['height']:.0f} px</figcaption></figure>")
    cards.append("</div>")
(KIT / "catalog.html").write_text("<!doctype html><meta charset=utf-8><title>Map library</title><style>body{font:12px sans-serif;margin:16px;background:#f5f4f0}.g{display:flex;flex-wrap:wrap;gap:10px}figure{margin:0;width:170px;height:170px;background:#fff;border:1px solid #ddd;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}figcaption{margin-top:6px}</style>" + "\n".join(cards), encoding="utf-8")
cards = [f"<figure><img src='../../{it['file']}' style='max-width:170px;max-height:120px'><figcaption><b>{it['id']}</b><br>{it['width']:.0f}x{it['height']:.0f}</figcaption></figure>" for it in items if it["proposed"]]
if cards:
    (LIB / "proposed/sheet.html").write_text("<!doctype html><meta charset=utf-8><style>body{font:12px sans-serif;margin:16px;background:#FBF9F4;display:flex;flex-wrap:wrap;gap:10px}figure{margin:0;width:190px;height:180px;background:#fff;border:1px solid #ddd;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}figcaption{margin-top:8px}</style>" + "\n".join(cards), encoding="utf-8")
print(len(items), "items:", {k: sum(i["kind"] == k for i in items) for k in ("space", "object", "icon")})
