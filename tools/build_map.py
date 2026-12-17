"""Turn a plan.json (image pixels, written by the tracer) into map.json (map pixels), in the plan's style."""
import json
import re
import math
import sys
from pathlib import Path

from common import load_style, map_folder, read_plan
from validate import check_plan, check_map


def inside(x, y, ring):
    hit = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def block_names(style):
    """Row and pack names a plan may use for a block of single pieces, such as cubicle/pack-08."""
    blocks = style.get("blocks")
    if not blocks:
        return None
    return re.compile(f"{re.escape(blocks['family'])}/({'|'.join(map(re.escape, blocks['kinds']))})-(\\d+)$")


def build(folder, style=None):
    plan = read_plan(folder)
    style = style or load_style(plan)
    library = style.library()
    warnings = check_plan(plan, folder, library, style)
    blocks = style.get("blocks") or {}
    stamp_name = block_names(style)
    zones = style["zones"]
    icon_sizes = style["icons"]["sizes"]
    item_icons = set(style["icons"]["item_icons"])
    rules = style["desks"]
    # with desk_width, the plan is resized so its main desk comes out at the template's own size
    if plan.get("desk_width"):
        s = library[plan.get("desk_template", style["desk_template"])]["width"] / plan["desk_width"]
    else:
        s = plan["scale"]

    def world(p):
        return [round(p[0] * s), round(p[1] * s)]

    def grid(p):
        return world(p)

    def cells(tid):
        """A row or pack is placed as single pieces side by side: (template, dx, dy, rotation, flip) per seat."""
        m = stamp_name.match(tid) if stamp_name else None
        if blocks.get("pinwheel") and tid == f"{blocks['family']}/pinwheel":
            base, cols, rows, mirror = blocks["pinwheel"], 2, 2, True
        elif m:
            rows = 2 if m[1].lower().endswith("pack") else 1
            base, cols, mirror = blocks["kinds"][m[1]], int(m[2]) // rows, False
        else:
            return None
        base = f"{blocks['family']}/{base}"
        t = library[base]
        cw, ch = t["width"], t["height"]
        return cols * cw, [(base, (c + 0.5 - cols / 2) * cw, (r + 0.5 - rows / 2) * ch, 180 if r else 0, (mirror and c % 2 == 0) != (r == 1))
                           for r in range(rows) for c in range(cols)]

    def template(tid, kind):
        if tid not in library or library[tid]["kind"] != kind:
            raise SystemExit(f"{tid} is not {'an' if kind[0] in 'aeiou' else 'a'} {kind} in the library")
        return library[tid]

    # walls -> vertices and edges, split wherever a vertex sits on another wall
    ids, vertices, segments = {}, [], []

    def vid(p):
        key = tuple(grid(p))
        if key not in ids:
            ids[key] = f"v{len(ids) + 1}"
            vertices.append({"id": ids[key], "x": key[0], "y": key[1]})
        return ids[key]

    for wall in plan["walls"]:
        pts = [vid(p) for p in wall["points"]]
        segments += [(a, b, wall["type"]) for a, b in zip(pts, pts[1:]) if a != b]
    pos = {v["id"]: (v["x"], v["y"]) for v in vertices}

    def on_segment(p, a, b):
        (px, py), (ax, ay), (bx, by) = pos[p], pos[a], pos[b]
        cross = (bx - ax) * (py - ay) - (by - ay) * (px - ax)
        dot = (px - ax) * (bx - ax) + (py - ay) * (by - ay)
        length2 = (bx - ax) ** 2 + (by - ay) ** 2
        return abs(cross) / math.sqrt(length2) < 1.5 and 0 < dot < length2

    changed = True
    while changed:
        changed = False
        for a, b, kind in list(segments):
            hit = next((p for p in pos if p not in (a, b) and on_segment(p, a, b)), None)
            if hit:
                segments.remove((a, b, kind))
                segments += [(a, hit, kind), (hit, b, kind)]
                changed = True
    seen, edges = set(), []
    for a, b, kind in segments:
        if frozenset((a, b)) not in seen:
            seen.add(frozenset((a, b)))
            edges.append({"id": f"e{len(edges) + 1}", "from": a, "to": b, "type": kind})

    def nearest_wall(p):
        best = None
        for e in edges:
            (ax, ay), (bx, by) = pos[e["from"]], pos[e["to"]]
            length2 = (bx - ax) ** 2 + (by - ay) ** 2
            t = max(0, min(1, ((p[0] - ax) * (bx - ax) + (p[1] - ay) * (by - ay)) / length2))
            q = (ax + t * (bx - ax), ay + t * (by - ay))
            d = math.dist(p, q)
            if best is None or d < best[0]:
                best = (d, q, e)
        return best

    # an opening is a break in a wall with no door: the wall edge is cut in two
    for o in plan.get("openings", []):
        _, q, e = nearest_wall(world(o["at"]))
        (ax, ay), (bx, by) = pos[e["from"]], pos[e["to"]]
        n = math.hypot(bx - ax, by - ay)
        ux, uy, half = (bx - ax) / n, (by - ay) / n, o["width"] * s / 2
        ta = (q[0] - ax) * ux + (q[1] - ay) * uy
        cut = []
        for t in (max(ta - half, 0), min(ta + half, n)):
            key = (round(ax + ux * t), round(ay + uy * t))
            if key not in ids:
                ids[key] = f"v{len(ids) + 1}"
                vertices.append({"id": ids[key], "x": key[0], "y": key[1]})
                pos[ids[key]] = key
            cut.append(ids[key])
        edges.remove(e)
        for a, b in ((e["from"], cut[0]), (cut[1], e["to"])):
            if a != b:
                edges.append({"id": "", "from": a, "to": b, "type": e["type"]})
    for i, e in enumerate(edges, 1):
        e["id"] = f"e{i}"

    door_lengths = dict(style["doors"]["default"])
    door_lengths.update({k: round(v * s) for k, v in plan.get("door_lengths", {}).items()})
    doors = []
    for i, d in enumerate(plan.get("doors", []), 1):
        _, q, e = nearest_wall(world(d["at"]))
        size = d.get("size", "medium")
        doors.append({"id": f"door-{i:03d}", "x": round(q[0]), "y": round(q[1]), "wallType": e["type"],
                      "size": size, "length": door_lengths[size] * (2 if d.get("double") else 1),
                      "double": bool(d.get("double")), "wall": e["id"]})

    windows = []
    for i, (a, b) in enumerate(plan.get("windows", []), 1):
        a, b = world(a), world(b)
        e = nearest_wall([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2])[2]
        qa, qb = nearest_wall(a)[1], nearest_wall(b)[1]
        windows.append({"id": f"window-{i:03d}", "x1": round(qa[0]), "y1": round(qa[1]),
                        "x2": round(qb[0]), "y2": round(qb[1]), "wallType": e["type"]})

    spaces = []

    def add_space(tid, at, rotation, note=None, size=None, flip=False, off=None):
        stamp = cells(tid)
        if stamp:
            width, parts = stamp
            size = size or plan.get("sizes", {}).get(tid)
            k = size / width if size else 1 / s
            a = math.radians(rotation)
            for n, (base, dx, dy, rot, mirrored) in enumerate(parts, 1):
                dx = -dx if flip else dx
                add_space(base, [at[0] + (dx * math.cos(a) - dy * math.sin(a)) * k, at[1] + (dx * math.sin(a) + dy * math.cos(a)) * k],
                          (rotation + rot) % 360, note, library[base]["width"] * k if size else None, bool(flip) != mirrored, [1] if off and n in off else None)
            return
        t = template(tid, "space")
        n = len(spaces) + 1
        first = sum(len(sp["labels"]) for sp in spaces) + 1
        labels = [style["seat_label"].format(n=first + k) for k in range(len(t.get("nodeAnchors", [0])))]
        x, y = world(at)
        space = {"id": f"shell-space-{n:03d}", "labels": labels, "template": tid, "category": "workspace",
                 "x": x, "y": y, "rotation": rotation}
        if flip:
            space["flip"] = True
        if off:
            space["unreservable"] = off
        if note:
            space["note"] = note
        if size:
            space["size"] = [round(size * s), round(size * s * t["height"] / t["width"])]
        spaces.append(space)

    for block in plan.get("desk_blocks", []):
        for y in block["ys"]:
            for x in block["xs"]:
                add_space(block["template"], [x, y], block["rotation"])
    for d in plan.get("desks", []):
        add_space(d["template"], d["at"], d.get("rotation", 0), d.get("note"), d.get("width"), d.get("flip"), d.get("unreservable"))

    sections = []
    for i, r in enumerate(plan.get("rooms", []), 1):
        if "polygon" in r:
            ring = [grid(p) for p in r["polygon"]]
        else:
            x1, y1, x2, y2 = r["rect"]
            ring = [grid(p) for p in ([x1, y1], [x2, y1], [x2, y2], [x1, y2])]
        capacity = zones[r["category"]]["capacity"]
        if capacity is not None and "capacity" in r:
            capacity = r["capacity"]
            if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity < 1:
                raise SystemExit(f"{r['name']}: capacity must be a whole number of 1 or more")
        sections.append({"id": f"section-{i:03d}", "type": "space-area", "category": r["category"], "name": r["name"],
                         "capacity": capacity, "polygon": ring, "shellSpaceId": f"shell-room-{i:03d}"})
        if "label_at" in r:
            sections[-1]["labelAt"] = world(r["label_at"])
        if "label_scale" in r or "label_at" in r:
            sections[-1]["labelScale"] = r.get("label_scale", 0.8)

    def placed(items, kind, prefix):
        out = []
        for i, o in enumerate(items, 1):
            t = template(o["template"], kind)
            x, y = world(o["at"])
            if "width" in o:
                w, h = round(o["width"] * s), round(o["width"] * s * t["height"] / t["width"])
            else:
                w, h = t["width"], t["height"]
            item = {"id": f"{prefix}-{i:03d}", "template": o["template"], "name": o.get("name", t["name"]),
                    "x": x, "y": y, "rotation": o.get("rotation", 0), "width": w, "height": h}
            if "note" in o:
                item["note"] = o["note"]
            out.append(item)
        return out

    # desks and furniture become one list of items; reservable ones carry a node
    items, sizes = [], {}
    for sp in spaces:
        items.append({"id": f"item-{len(items) + 1:03d}", "template": sp["template"], "x": sp["x"], "y": sp["y"],
                      "rotation": sp["rotation"], "labels": sp["labels"], "reservable": {"mode": "single"}})
        for key in ("size", "flip", "unreservable"):
            if key in sp:
                items[-1][key] = sp[key]
    for o, src in zip(placed(plan.get("objects", []), "object", "object"), plan.get("objects", [])):
        t = library[o["template"]]
        item = {"id": f"item-{len(items) + 1:03d}", "template": o["template"], "x": o["x"], "y": o["y"],
                "rotation": o["rotation"], "reservable": None}
        if "width" in src:
            item["size"] = [o["width"], o["height"]]
        if src.get("flip"):
            item["flip"] = True
        if "reservable" in src:
            if not t["reservableOption"]:
                raise SystemExit(f"{o['template']} has no reservable toggle")
            item["reservable"] = src["reservable"]
            item["labels"] = [src.get("label", t["name"])]
        if "note" in o:
            item["note"] = o["note"]
        items.append(item)
    for item in items:
        t = library[item["template"]]
        sizes[item["template"]] = [t["width"], t["height"]]
        for sec in sections:
            if not zones[sec["category"]]["holds_furniture"] and inside(item["x"], item["y"], sec["polygon"]):
                raise SystemExit(f"{item['template']} sits inside {sec['name']}: a {zones[sec['category']]['label'].lower()} is a zone and holds no furniture")
    # one width per template; height follows the template's own proportions
    for tid, w in plan.get("sizes", {}).items():
        if cells(tid):
            continue
        if tid not in library:
            raise SystemExit(f"{tid} is not in the library")
        sizes[tid] = [round(w * s), round(w * s * library[tid]["height"] / library[tid]["width"])]
    counters = []
    for n, c in enumerate(plan.get("counters", []), 1):
        (x1, y1), (x2, y2) = world(c["rect"][:2]), world(c["rect"][2:])
        counters.append({"id": f"counter-{n:03d}", "kind": c.get("kind", "counter"), "x": (x1 + x2) / 2, "y": (y1 + y2) / 2, "width": x2 - x1, "height": y2 - y1})
    # wall-coloured polygons painted over everything but doors, windows and icons
    fillers = []
    for n, f in enumerate(plan.get("fillers", []), 1):
        if "polygon" in f:
            ring = [world(p) for p in f["polygon"]]
        else:
            x1, y1, x2, y2 = f["rect"]
            ring = [world(p) for p in ([x1, y1], [x2, y1], [x2, y2], [x1, y2])]
        fillers.append({"id": f"filler-{n:03d}", "type": "wall-filler", "polygon": ring})
    stairs = []
    for n, st in enumerate(plan.get("stairs", []), 1):
        out = {"id": f"stairs-{n:03d}", "kind": st.get("kind", "switchback"), "up": st["up"]}
        if out["kind"] == "spiral":
            r = round(st["r"] * s)
            out.update(centre=world(st["centre"]), r=[max(8, round(r * 0.22)), r], angles=[0, 340])
        elif out["kind"] == "curved":
            out.update(centre=world(st["centre"]), r=[round(v * s) for v in st["r"]], angles=st["angles"])
        else:
            (x1, y1), (x2, y2) = world(st["rect"][:2]), world(st["rect"][2:])
            out.update(x=(x1 + x2) / 2, y=(y1 + y2) / 2, width=x2 - x1, height=y2 - y1, start=st.get("start", "right"))
        stairs.append(out)
    # desks must not touch: keep a gap between any two desk pieces
    def box(item):
        w, h = item.get("size") or sizes[item["template"]]
        if item["rotation"] % 180 == 90:
            w, h = h, w
        return item["x"] - w / 2, item["y"] - h / 2, item["x"] + w / 2, item["y"] + h / 2
    desks = [i for i in items if library[i["template"]]["kind"] == "space"]
    for n, a in enumerate(desks):
        for c in desks[n + 1:]:
            (ax1, ay1, ax2, ay2), (cx1, cy1, cx2, cy2) = box(a), box(c)
            gap = max(cx1 - ax2, ax1 - cx2, cy1 - ay2, ay1 - cy2)
            touching = any(a["template"].startswith(k) and c["template"].startswith(k) for k in rules["may_touch"])
            exempt = any(a["template"].startswith(k) for k in rules["touch_overlap_exempt"])
            if not touching and gap < rules["min_gap"] or touching and gap < -rules["touch_overlap"] and not exempt:
                raise SystemExit(f"{a['id']} and {c['id']} are {gap:.0f} px apart; desks need at least {rules['min_gap']}")
    walls = {k: round(v * s) for k, v in plan.get("wall_thickness", {}).items()} or dict(style["walls"]["default"])
    nodes = {"single": style["nodes"]["single"], "multi": style["nodes"]["multi"]}

    # two icon tiers: small for an item on the floor, larger for a room or area, larger again in a very big room
    words = lambda name: {w for w in re.findall(r"[a-z]+", name.lower()) if len(w) > 2}
    icons = placed(plan.get("icons", []), "icon", "icon")
    for icon, src in zip(icons, plan.get("icons", [])):
        home = next((sec for sec in sections if inside(icon["x"], icon["y"], sec["polygon"])), None)
        named = home and words(icon["name"]) & words(home["name"])
        tier = src.get("size") or ("item" if icon["template"].split("/")[1] in item_icons and not named else "room")
        if tier == "room" and named:
            xs, ys = [p[0] for p in home["polygon"]], [p[1] for p in home["polygon"]]
            if min(max(xs) - min(xs), max(ys) - min(ys)) >= style["icons"]["large_zone"]:
                tier = "large"
        icon["tier"], icon["width"], icon["height"] = tier, icon_sizes[tier], icon_sizes[tier]

    shell = {
        "format": style["format"],
        "sizes": dict(sorted(sizes.items())),
        "nodeSize": nodes,
        "wallThickness": walls,
        "doorLengths": door_lengths,
        "iconSize": dict(icon_sizes),
        "floorTextureKey": plan.get("floor", style["floor"]),
        "source": {"image": Path(plan["image"]).name, "image_size": list(plan["image_size"]), "scale": round(s, 4)},
        "size": world(plan["image_size"]),
        "outline": [world(p) for w in plan["walls"] if w["type"] == "exterior" for p in w["points"]],
        "foundation": {"vertices": vertices, "edges": edges, "strokeColor": style["walls"]["color"]},
        "doors": doors,
        "windows": windows,
        "sections": sections,
        "fillers": fillers,
        "stairs": stairs,
        "counters": counters,
        "items": sorted(items, key=lambda i: not i["template"].startswith(tuple(style["draw_first"]))),
        "icons": icons,
        "missing": plan.get("missing", []),
    }
    seats = sum(len(i.get("labels", [0])) for i in items if i["reservable"])
    if plan.get("expected_seats") is not None and seats != plan["expected_seats"]:
        raise SystemExit(f"{folder.name}: {seats} seats placed, {plan['expected_seats']} counted on the plan")
    # a seat switched off in the plan is a desk that cannot be booked
    for item in items:
        if item.pop("unreservable", None):
            item["reservable"] = None
    problems = check_map(shell, library)
    if problems:
        raise SystemExit(f"{folder.name}: the map would be refused on import\n  " + "\n  ".join(problems))
    (folder / "map.json").write_text(json.dumps(shell, indent=1), encoding="utf-8", newline="\n")
    source = folder / Path(plan["image"]).name
    if source.exists():
        from PIL import Image
        Image.open(source).convert("RGB").resize(tuple(shell["size"]), Image.LANCZOS).save(folder / "background.png")
    nodes = sum(len(i.get("labels", [0])) for i in items if i["reservable"])
    low, high = style["walls"]["limits"]
    for k, v in walls.items():
        if not low <= v <= high:
            warnings.append(f"{k} wall thickness {v} px is outside {low} to {high}")
    low, high = style["doors"]["limits"]
    for d in doors:
        if not low <= d["length"] <= high:
            warnings.append(f"{d['id']} length {d['length']} px is outside {low} to {high}")
    desks = [i for i in items if library[i["template"]]["kind"] == "space"]
    if plan.get("expected_seats") is None:
        warnings.append("expected_seats is not set: seats were not checked against a count")
    if shell["missing"]:
        warnings.append(f"{len(shell['missing'])} missing items listed in the plan")
    print(f"{folder.name}: map {shell['size'][0]} x {shell['size'][1]} px, scale {shell['source']['scale']}")
    print(f"  desks    {len(desks)} ({nodes} reservable seats)")
    print(f"  rooms    {len(sections)}")
    print(f"  objects  {len(items) - len(desks)}")
    print(f"  icons    {len(icons)}")
    print(f"  walls    {len(edges)} edges, {len(doors)} doors, {len(windows)} windows, {len(fillers)} fillers, {len(stairs)} stairs, {len(counters)} counters")
    print(f"  warnings {len(warnings)}")
    for w in warnings:
        print(f"    - {w}")
    return shell


if __name__ == "__main__":
    for name in sys.argv[1:]:
        build(map_folder(name))
