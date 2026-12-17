"""Draw a shell map.json as map.html (inline SVG, library art linked by path)."""
import json
import re
import os
import math
import sys

from common import load_style, map_folder, read_plan


def floor_tile(floors, key):
    """Tile size and SVG body for a floor key such as planks.ash. Each kind has its own pattern; the style gives the colours."""
    kind, variant = key.split(".")
    c = floors[kind][variant]
    box = lambda x, y, w, h, fill, extra="": f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"{extra}/>'
    out = []
    if kind == "planks":
        t1, t2, t3, seam = c
        for i, (tone, x) in enumerate(((t1, 0), (t2, 64), (t3, 32), (t2, 80), (t1, 16), (t3, 48))):
            out += [box(0, i * 16, 96, 16, tone), box(0, i * 16, 96, 0.75, seam, ' opacity="0.3"'), box(x, i * 16, 0.75, 16, seam, ' opacity="0.45"')]
        return 96, "".join(out)
    if kind == "carpetTiles":
        a, b, seam = c
        for x, y, tone in ((0, 0, a), (32, 0, b), (0, 32, b), (32, 32, a)):
            out += [box(x, y, 32, 32, tone), box(x, y, 32, 0.5, seam, ' opacity="0.14"'), box(x, y, 0.5, 32, seam, ' opacity="0.14"')]
        return 64, "".join(out)
    t1, t2, t3, grout = c
    out.append(box(0, 0, 64, 64, grout))
    for x, y, tone in ((0, 0, t1), (32, 0, t2), (16, 32, t3), (48, 32, t1), (-16, 32, t1)):
        out.append(box(x + 0.4, y + 0.4, 31.2, 31.2, tone))
    return 64, "".join(out)


TREAD = 14


def head(x, y, dx, dy, ARROW, size=9):
    n = math.hypot(dx, dy)
    dx, dy = dx / n * size, dy / n * size
    return f'<path d="M{x - dx - dy * 0.6:.1f} {y - dy + dx * 0.6:.1f}L{x:.1f} {y:.1f}L{x - dx + dy * 0.6:.1f} {y - dy - dx * 0.6:.1f}" {ARROW}/>'


def stairs(st, style):
    """Treads across the whole stair, a rail on top, and an arrow that starts at UP and follows the climb."""
    c = style["stairs"]
    STEP = f'stroke="{c["step"]}" stroke-width="2"'
    ARROW = f'fill="none" stroke="{c["arrow"]}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"'
    UP = f'font-family="{style["text"]["font"]}" font-weight="800" font-size="13" fill="{c["arrow"]}" text-anchor="middle"'
    if st["kind"] in ("curved", "spiral"):
        (cx, cy), (r1, r2), (a1, a2) = st["centre"], st["r"], st["angles"]
        pt = lambda r, a: (cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
        arc = lambda r, a, b: f'A{r} {r} 0 {int(abs(b - a) > 180)} {int(b > a)} {pt(r, b)[0]:.1f} {pt(r, b)[1]:.1f}'
        (x1, y1), (x2, y2) = pt(r2, a1), pt(r1, a2)
        out = [f'<path d="M{x1:.1f} {y1:.1f}{arc(r2, a1, a2)}L{x2:.1f} {y2:.1f}{arc(r1, a2, a1)}Z" fill="{c["fill"]}"/>']
        count = max(2, round(math.radians(abs(a2 - a1)) * (r1 + r2) / 2 / TREAD))
        for k in range(count + 1):
            a = a1 + (a2 - a1) * k / count
            (xa, ya), (xb, yb) = pt(r1, a), pt(r2, a)
            out.append(f'<line x1="{xa:.1f}" y1="{ya:.1f}" x2="{xb:.1f}" y2="{yb:.1f}" {STEP}/>')
        x0, y0 = pt(r1, a1)
        out.append(f'<path d="M{x0:.1f} {y0:.1f}{arc(r1, a1, a2)}" fill="none" stroke="{c["step"]}" stroke-width="9" stroke-linecap="round"/>')
        out.append(f'<path d="M{x0:.1f} {y0:.1f}{arc(r1, a1, a2)}" fill="none" stroke="{c["rail"]}" stroke-width="6" stroke-linecap="round"/>')
        lo, hi = (a2, a1) if st["up"] == "ccw" else (a1, a2)
        pad = 8 if hi > lo else -8
        rm = (r1 + r2) / 2
        (xs, ys), (xe, ye), (xp, yp) = pt(rm, lo + pad), pt(rm, hi - pad), pt(rm, hi - pad * 1.4)
        out.append(f'<path d="M{xs:.1f} {ys:.1f}{arc(rm, lo + pad, hi - pad)}" {ARROW}/>' + head(xe, ye, xe - xp, ye - yp, ARROW))
        tx, ty = pt(r1 - 18, lo)
        if st["kind"] == "spiral":
            tx, ty = pt(r2 + 20, lo)
            out.append(f'<circle cx="{cx}" cy="{cy}" r="{r1}" fill="{c["rail"]}" stroke="{c["step"]}" stroke-width="2"/>')
        return "".join(out) + f'<text x="{tx:.1f}" y="{ty + 5:.1f}" {UP}>UP</text>'
    turn = {"n": 0, "e": 90, "s": 180, "w": 270}[st["up"]]
    across, along = (st["width"], st["height"]) if turn % 180 == 0 else (st["height"], st["width"])
    a = math.radians(turn)
    place = lambda x, y: (st["x"] + x * math.cos(a) - y * math.sin(a), st["y"] + x * math.sin(a) + y * math.cos(a))
    out = [f'<g transform="translate({st["x"]} {st["y"]}) rotate({turn})">',
           f'<rect x="{-across / 2}" y="{-along / 2}" width="{across}" height="{along}" fill="{c["fill"]}"/>']
    count = max(2, round(along / TREAD))
    for k in range(count + 1):
        y = -along / 2 + along * k / count
        out.append(f'<line x1="{-across / 2}" y1="{y:.1f}" x2="{across / 2}" y2="{y:.1f}" {STEP}/>')
    if st["kind"] == "straight":
        out.append(f'<path d="M0 {along / 2 - 6}V{-along / 2 + 8}" {ARROW}/>' + head(0, -along / 2 + 8, 0, -1, ARROW) + "</g>")
        tx, ty = place(0, along / 2 + 12)
    else:
        lane = across / 4 * (1 if st.get("start", "right") == "right" else -1)
        out.append(f'<rect x="-7" y="{-along / 2 - 5}" width="14" height="{along + 10}" rx="4" fill="{c["rail"]}" stroke="{c["step"]}" stroke-width="2"/>')
        out.append(f'<path d="M{lane} {along / 2 - 6}V{-along / 2 - 14}H{-lane}V{along / 2 - 10}" {ARROW}/>' + head(-lane, along / 2 - 10, 0, 1, ARROW) + "</g>")
        tx, ty = place(lane, along / 2 + 12)
    return "".join(out) + f'<text x="{tx:.1f}" y="{ty + 5:.1f}" {UP}>UP</text>'


def inside(x, y, ring):
    hit = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def words(name):
    return {w for w in re.findall(r"[a-z]+", name.lower()) if len(w) > 2}


def render(folder, style=None):
    m = json.loads((folder / "map.json").read_text(encoding="utf-8"))
    style = style or load_style(read_plan(folder))
    files = style.library()
    text = style["text"]
    FONT = f'font-family="{text["font"]}" font-weight="700" fill="{text["color"]}" text-anchor="middle"'
    HALO = f'stroke="{text["halo"]}" stroke-opacity="0.7" stroke-width="5" stroke-linejoin="round" paint-order="stroke"'
    wall_color, nodes = style["walls"]["color"], style["nodes"]
    pos = {v["id"]: (v["x"], v["y"]) for v in m["foundation"]["vertices"]}
    edges = {e["id"]: e for e in m["foundation"]["edges"]}
    w, h = m["size"]
    up = os.path.relpath(style.dir, folder).replace(os.sep, "/")
    WALL = m["wallThickness"]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%">',
           f'<rect width="{w}" height="{h}" fill="{style["background"]}"/>']

    floor = " ".join(f"{x},{y}" for x, y in m["outline"])
    size, tile = floor_tile(style["floors"], m.get("floorTextureKey", style["floor"]))
    out.append(f'<defs><pattern id="floor" width="{size}" height="{size}" patternUnits="userSpaceOnUse">{tile}</pattern></defs>')
    out.append(f'<polygon points="{floor}" fill="url(#floor)"/>')

    for sec in m["sections"]:
        c = style["zones"].get(sec["category"], {}).get("color", style["zone_color"])
        pts = " ".join(f"{x},{y}" for x, y in sec["polygon"])
        out.append(f'<polygon points="{pts}" fill="{c}" fill-opacity="0.22" stroke="{c}" stroke-width="3" stroke-dasharray="12 8"/>')

    def image(item, iw, ih):
        f = files[item["template"]]["file"]
        return (f'<g transform="translate({item["x"]} {item["y"]}) rotate({item.get("rotation", 0)}){" scale(-1 1)" if item.get("flip") else ""}">'
                f'<image href="{up}/{f}" x="{-iw / 2}" y="{-ih / 2}" width="{iw}" height="{ih}" preserveAspectRatio="none"/></g>')

    out += [stairs(st, style) for st in m.get("stairs", [])]

    # counters, cabinets and panels: outlines first, then fills, so touching rectangles read as one piece; walls go on top
    strips = style["counters"]
    for stroke in (True, False):
        for c in m.get("counters", []):
            fill, edge = strips[c.get("kind", "counter")]
            box = f'x="{c["x"] - c["width"] / 2}" y="{c["y"] - c["height"] / 2}" width="{c["width"]}" height="{c["height"]}"'
            out.append(f'<rect {box} fill="{fill}"' + (f' stroke="{edge}" stroke-width="{8 if c.get("kind", "counter") == "counter" else 3}"/>' if stroke else "/>"))
    for item in m["items"]:
        iw, ih = item.get("size") or m["sizes"][item["template"]]
        out.append(image(item, iw, ih))

    for e in edges.values():
        (x1, y1), (x2, y2) = pos[e["from"]], pos[e["to"]]
        out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{wall_color}" stroke-width="{WALL[e["type"]]}" stroke-linecap="round"/>')

    for f in m.get("fillers", []):
        pts = " ".join(f"{x},{y}" for x, y in f["polygon"])
        out.append(f'<polygon points="{pts}" fill="{wall_color}"/>')

    for win in m["windows"]:
        t = WALL[win["wallType"]] * 0.75
        line = f'x1="{win["x1"]}" y1="{win["y1"]}" x2="{win["x2"]}" y2="{win["y2"]}"'
        out.append(f'<line {line} stroke="{style["windows"]["outer"]}" stroke-width="{t}"/><line {line} stroke="{style["windows"]["inner"]}" stroke-width="{t * 0.6}"/>')

    for d in m["doors"]:
        e = edges[d["wall"]]
        (x1, y1), (x2, y2) = pos[e["from"]], pos[e["to"]]
        n = math.hypot(x2 - x1, y2 - y1)
        ux, uy, half = (x2 - x1) / n, (y2 - y1) / n, d["length"] / 2
        out.append(f'<line x1="{d["x"] - ux * half}" y1="{d["y"] - uy * half}" x2="{d["x"] + ux * half}" y2="{d["y"] + uy * half}" '
                   f'stroke="{style["doors"]["color"]}" stroke-width="{WALL[d["wallType"]]}"/>')
        if d.get("double"):
            t = WALL[d["wallType"]] / 2
            out.append(f'<line x1="{d["x"] + uy * t}" y1="{d["y"] - ux * t}" x2="{d["x"] - uy * t}" y2="{d["y"] + ux * t}" stroke="{style["doors"]["gap_color"]}" stroke-width="3"/>')

    # an icon inside a zone of the same name carries the zone's label under it; any other icon is labelled with its own name
    anchor = {}
    for sec in m["sections"]:
        for i in m["icons"]:
            if i["id"] not in anchor.values() and words(i["name"]) & words(sec["name"]) and inside(i["x"], i["y"], sec["polygon"]):
                anchor[sec["id"]] = i["id"]
                break
    for i in m["icons"]:
        size = i["width"]
        out.append(image(i, size, size))
        if i["id"] in anchor.values():
            continue
        out.append(f'<text x="{i["x"]}" y="{i["y"] + size / 2 + size * 0.36:.0f}" font-size="{size * 0.34:.0f}" {FONT} '
                   f'stroke="{text["halo"]}" stroke-width="{size * 0.09:.1f}" stroke-linejoin="round" paint-order="stroke">{i["name"]}</text>')

    kinds = {key: zone["label"] for key, zone in style["zones"].items()}
    for sec in m["sections"]:
        ring = sec["polygon"]
        pairs = list(zip(ring, ring[1:] + ring[:1]))
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in pairs) / 2
        cx = sum((a[0] + b[0]) * (a[0] * b[1] - b[0] * a[1]) for a, b in pairs) / (6 * area)
        cy = sum((a[1] + b[1]) * (a[0] * b[1] - b[0] * a[1]) for a, b in pairs) / (6 * area)
        k = max(0.6, min(2.2, min((max(p[0] for p in ring) - min(p[0] for p in ring)) / (max(len(sec["name"]), 12) * 26), (max(p[1] for p in ring) - min(p[1] for p in ring)) / 170)))
        if "labelAt" in sec:
            cx, cy = sec["labelAt"]
        k = sec.get("labelScale", k)
        lines = [(kinds.get(sec["category"], ""), 26 * k), (sec["name"], 38 * k)]
        if sec["id"] in anchor:
            icon = next(i for i in m["icons"] if i["id"] == anchor[sec["id"]])
            k = min(k, 0.7)
            k = max(k, 0.9) if icon["tier"] == "large" else k
            lines = [(sec["name"], 38 * k)]
            cx, cy = icon["x"], icon["y"] + icon["width"] / 2 + 24 * k
        top = cy
        if sec.get("capacity"):
            lines.append((f'Capacity: {sec["capacity"]}', 26 * k))
        y = cy - 22 * k * (len(lines) - 1) if sec["id"] not in anchor else top
        for text, size in lines:
            out.append(f'<text x="{cx}" y="{y + size / 3}" font-size="{size:.0f}" {FONT} {HALO}>{text}</text>')
            y += 46 * k
    # reservation nodes: one size for single, slightly bigger with the open-slot count for multi
    for item in m["items"]:
        r = item["reservable"]
        if not r:
            continue
        a = math.radians(item.get("rotation", 0))
        t = files[item["template"]]
        iw = (item.get("size") or m["sizes"][item["template"]])[0]
        k = iw / t["width"]
        d = m["nodeSize"][r["mode"]]
        for n, (ax, ay) in enumerate(t.get("nodeAnchors", [[0, 0]]), 1):
            if n in item.get("unreservable", []):
                continue
            if item.get("flip"):
                ax = -ax
            nx = item["x"] + (ax * math.cos(a) - ay * math.sin(a)) * k
            ny = item["y"] + (ax * math.sin(a) + ay * math.cos(a)) * k
            out.append(f'<circle cx="{nx}" cy="{ny}" r="{d / 2}" fill="{nodes["fill"]}" stroke="{nodes["stroke"]}" stroke-width="4"/>')
        nx, ny = item["x"], item["y"]
        if r["mode"] == "multi":
            out.append(f'<text x="{nx}" y="{ny + 8}" font-size="24" {FONT}>{r["slots"]}</text>')

    out.append("</svg>")
    page = f"<!doctype html><meta charset=utf-8><style>body{{margin:0;background:{style['background']}}}</style>" + "\n".join(out)
    (folder / "map.html").write_text(page, encoding="utf-8")
    print("wrote", folder / "map.html")
    return page


if __name__ == "__main__":
    for name in sys.argv[1:]:
        render(map_folder(name))
