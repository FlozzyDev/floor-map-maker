"""Draw the office style's own pieces as SVG files, all from one set of shapes and colours.

draw_pieces.py [folder]   writes to styles/office/library/proposed unless a folder is given.
"""
import math
import sys
from pathlib import Path

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "styles" / "office" / "library" / "proposed"
SURF, EDGE, LIGHT, FLOOR = "#B3AC9E", "#8A8578", "#D8D2C7", "#EDEAE3"
LEAF, LEAF2 = "#557B4E", "#7BA06B"


def save(path, w, h, body):
    f = OUT / path
    f.parent.mkdir(parents=True, exist_ok=True)
    name = f.stem.split("_")[0].split("-", 1)[-1]
    f.write_text(f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg">\n'
                 f'<g id="{name}">\n' + "\n".join(body) + "\n</g>\n</svg>\n", encoding="utf-8")


def themed(cls, stroke):
    return f"{cls} themeable-2-stroke" if stroke == SURF and cls == "themeable" else cls


def rect(x, y, w, h, fill, rx=3, cls="themeable-2", stroke=None, extra=""):
    s = f' stroke="{stroke}" stroke-width="1.5"' if stroke else ""
    cls = themed(cls, stroke)
    return f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"{s}{extra}/>'


def seat(cx, cy, angle=0):
    return rect(cx - 13, cy - 10, 26, 20, EDGE, 6, "neutral", extra=f' transform="rotate({angle} {cx} {cy})"')


def surface(x, y, w, h):
    return rect(x + 0.75, y + 0.75, w - 1.5, h - 1.5, SURF, 3, "themeable-2", EDGE).replace("<rect", '<rect id="baseVisual"', 1)


def portrait(cx, cy, n=""):
    return f'<circle id="portrait{n}" cx="{cx}" cy="{cy}" r="11" fill="none"/>'


def desk(variant, w, h, extra=()):
    save(f"desks/desk/{variant}_desk_template.svg", w, h, [seat(w / 2, 10), surface(0, 12, w, h - 12), *extra, portrait(w / 2, 9)])


def tabletop(x, y, w, h, rx=3):
    return rect(x + 0.75, y + 0.75, w - 1.5, h - 1.5, LIGHT, rx, "themeable", SURF)


def chair(cx, cy, angle=0):
    return rect(cx - 12, cy - 9, 24, 18, SURF, 5, "themeable-2", extra=f' transform="rotate({angle} {cx} {cy})"')


def ring(cx, cy, r, n, start=0):
    return [(cx + r * math.sin(math.radians(start + 360 * k / n)), cy - r * math.cos(math.radians(start + 360 * k / n)), start + 360 * k / n) for k in range(n)]


def couch(variant, order, seats):
    w = 16 + 60 * seats if seats > 1 else 56
    body = [rect(0, 0, w, 56, SURF, 6), rect(9, 9, w - 18, 47, LIGHT, 3, "themeable")]
    for k in range(1, seats):
        body.append(rect(9 + (w - 18) * k / seats - 0.75, 13, 1.5, 39, SURF, 0.75))
    save(f"objects/seating/couch/{order}-{variant}.svg", w, 56, body)


def plant(variant, order, size, leaves):
    c = size / 2
    body = [f'<circle class="themeable-2" cx="{c}" cy="{c}" r="{c * 0.62}" fill="{SURF}"/>',
            f'<circle class="neutral" cx="{c}" cy="{c}" r="{c * 0.5}" fill="{EDGE}"/>', *leaves]
    save(f"objects/decor/pottedPlant/{order}-{variant}.svg", size, size, body)


def leaf(cx, cy, length, width, angle, fill):
    return (f'<ellipse class="accent-foliage" cx="{cx}" cy="{cy - length / 2}" rx="{width / 2}" ry="{length / 2}" fill="{fill}" '
            f'transform="rotate({angle} {cx} {cy})"/>')


def blob(cx, cy, r, fill=LEAF):
    return f'<circle class="accent-foliage" cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="{fill}"/>'


desk("standard", 64, 56)
desk("solid", 48, 54)
desk("wide", 80, 56)
desk("deep", 48, 80)
desk("standing", 80, 56, [rect(8, 24, 64, 3, EDGE, 1.5, "neutral"), rect(8, 45, 64, 3, EDGE, 1.5, "neutral")])
corner = (f'<path id="baseVisual" class="themeable-2" d="M47 0.75H76.25Q79.25 0.75 79.25 3.75V76.25Q79.25 79.25 76.25 79.25H3.75Q0.75 79.25 0.75 76.25V47'
          f'Q0.75 44 3.75 44H41Q44 44 44 41V3.75Q44 0.75 47 0.75Z" fill="{SURF}" stroke="{EDGE}" stroke-width="1.5"/>')
save("desks/desk/corner_desk_template.svg", 80, 80, [seat(33, 33, -45), corner, portrait(31, 31)])

for n in (3, 4, 5):
    w = 30 * n + 20
    stools = [f'<circle class="themeable-2" cx="{25 + 30 * k}" cy="34" r="9" fill="{SURF}"/>' for k in range(n)]
    save(f"objects/tables/counterTable/stools-{n:02d}.svg", w, 44, [*stools, tabletop(0, 0, w, 30)])

for n in (2, 4, 6, 8, 10, 12):
    w = 34 * (n // 2) + 16
    chairs = [chair(25 + 34 * k, y, a) for k in range(n // 2) for y, a in ((9, 0), (55, 180))]
    save(f"objects/tables/rectTableChairs/chairs-{n:02d}.svg", w, 64, [*chairs, tabletop(0, 10, w, 44)])

for n in (2, 3, 4):
    chairs = [chair(x, y, a) for x, y, a in ring(48, 48, 37, n)]
    save(f"objects/tables/roundTableChairs/slim-{n:02d}.svg", 96, 96, [*chairs, f'<circle class="themeable themeable-2-stroke" cx="48" cy="48" r="29" fill="{LIGHT}" stroke="{SURF}" stroke-width="1.5"/>'])

save("objects/tables/squareTableChairs/slim-04.svg", 96, 96, [*[chair(x, y, a) for x, y, a in ring(48, 48, 37, 4)], tabletop(20, 20, 56, 56)])
save("objects/tables/coffeeTable/30-oval.svg", 80, 44, [f'<ellipse class="themeable themeable-2-stroke" cx="40" cy="22" rx="39.25" ry="21.25" fill="{LIGHT}" stroke="{SURF}" stroke-width="1.5"/>'])

couch("slimArm", 45, 1)
couch("slimThree", 70, 3)
couch("slimFour", 80, 4)
save("objects/seating/couch/90-slimCorner.svg", 136, 136, [
    rect(0, 0, 136, 56, SURF, 6), rect(0, 0, 56, 136, SURF, 6),
    rect(9, 9, 118, 47, LIGHT, 3, "themeable"), rect(9, 9, 47, 118, LIGHT, 3, "themeable"),
    rect(55.25, 13, 1.5, 39, SURF, 0.75), rect(13, 55.25, 39, 1.5, SURF, 0.75)])

for n in (3, 4):
    w = 30 * n + 2
    seats = [rect(3 + 30 * k, 6, 26, 24, LIGHT, 5, "themeable", SURF) for k in range(n)]
    save(f"objects/seating/rowSeating/seats-{n:02d}.svg", w, 32, [rect(0, 0, w, 10, SURF, 3), *seats])

plant("bush", 60, 48, [blob(24 + 11 * math.sin(a), 24 - 11 * math.cos(a), 9) for a in (0, 1.26, 2.51, 3.77, 5.03)] + [blob(24, 24, 9, LEAF2), blob(19, 19, 4, LEAF2), blob(30, 27, 4, LEAF2)])
plant("fern", 70, 48, [leaf(24, 24, 22 if k % 2 else 18, 8, 45 * k, LEAF if k % 2 else LEAF2) for k in range(8)])
plant("palm", 80, 64, [leaf(32, 32, 31, 11, 60 * k, LEAF) for k in range(6)] + [leaf(32, 32, 20, 8, 30 + 60 * k, LEAF2) for k in range(6)])
row = [rect(0, 0, 160, 32, SURF, 4), rect(4, 4, 152, 24, EDGE, 3, "neutral")]
for k in range(5):
    cx = 20 + 30 * k
    row += [blob(cx - 5, 14, 7), blob(cx + 6, 18, 7), blob(cx, 15, 5, LEAF2)]
save("objects/decor/pottedPlant/90-planterRow.svg", 160, 32, row)

for n, w in ((2, 72), (4, 104)):
    side = [chair(22 + 32 * k, y, a) for k in range(n // 2) for y, a in ((15, 0), (65, 180))]
    save(f"objects/structure/meetingPod/pod-{n:02d}.svg", w, 80, [
        rect(0, 0, w, 80, SURF, 6), rect(5, 5, w - 10, 70, FLOOR, 4, "neutral"), *side,
        tabletop(12, 28, w - 24, 24), rect(w - 6, 28, 6, 24, FLOOR, 0, "neutral")])

steps = [rect(0.75, 0.75, 62.5, 126.5, LIGHT, 3, "themeable", SURF)]
steps += [rect(1.5, 12 + 13 * k, 61, 1.5, SURF, 0) for k in range(9)]
save("objects/structure/stairs/straight.svg", 64, 128, steps)

icon = ['<rect class="icon-bg" x="1.5" y="1.5" width="45" height="45" rx="8" fill="#FFFFFF" stroke="#E5E0D5" stroke-width="1"/>']
for y in (10, 20, 30):
    icon.append(f'<path class="tint" fill-rule="evenodd" clip-rule="evenodd" d="M12 {y}H36Q38 {y} 38 {y + 2}V{y + 6}Q38 {y + 8} 36 {y + 8}H12Q10 {y + 8} 10 {y + 6}V{y + 2}Q10 {y} 12 {y}Z'
                f'M14 {y + 3}H17V{y + 5}H14ZM20 {y + 3}H23V{y + 5}H20Z" fill="{EDGE}"/>')
f = OUT / "icons/technical/iconServerRoom.svg"
f.parent.mkdir(parents=True, exist_ok=True)
f.write_text('<svg width="48" height="48" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">\n' + "\n".join(icon) + "\n</svg>\n", encoding="utf-8")


def cubicle(variant, straight=False, cw=72, ch=72):
    ch = 60 if straight else ch
    if straight:
        ax, ay, body = 36, 22, [seat(36, 22), surface(4, 30, 64, 26)]
    else:
        ax, ay = 40, ch - 40
        body = [seat(ax, ay, 45), f'<path id="baseVisual" class="themeable-2" d="M4 14H28V{ch - 26}H{cw - 4}V{ch - 2}H4Z" fill="{SURF}" stroke="{EDGE}" stroke-width="1.5" stroke-linejoin="round"/>']
    # panels are centred on the cell edge, so two cells side by side share one divider
    panel = f'stroke="{EDGE}" stroke-width="4"'
    body.append(f'<line class="neutral" x1="0" y1="{ch}" x2="{cw}" y2="{ch}" {panel}/>')
    body += [f'<line class="neutral" x1="{x}" y1="8" x2="{x}" y2="{ch}" {panel}/>' for x in (0, cw)]
    save(f"desks/cubicle/{variant}_cubicle_template.svg", cw, ch, [*body, portrait(ax, ay)])


cubicle("single")
cubicle("wide", cw=92)
cubicle("straight", straight=True)

wing = (f'<path id="baseVisual" class="themeable-2" d="M48 62L4 37L13 15L48 35L83 15L92 37Z" fill="{SURF}" stroke="{EDGE}" stroke-width="1.5" stroke-linejoin="round"/>')
save("desks/desk/wing_desk_template.svg", 96, 64, [seat(48, 22), wing, portrait(48, 20)])
print("cubicles drawn")

crescent = f'<path id="baseVisual" class="themeable-2" d="M2 110A108 108 0 0 1 110 2V38A72 72 0 0 0 38 110Z" fill="{SURF}" stroke="{EDGE}" stroke-width="1.5" stroke-linejoin="round"/>'
save("desks/desk/crescent_desk_template.svg", 112, 112, [seat(70, 70, -45), crescent, portrait(68, 68)])


def obj(path, w, h, body):
    save(f"objects/{path}.svg", w, h, body)


def ell(cx, cy, rx, ry, fill=LIGHT, stroke=SURF, cls="themeable", extra=""):
    cls = themed(cls, stroke)
    return f'<ellipse class="{cls}" cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"{extra}/>'


def shape(d, fill, cls="themeable-2", stroke=None, extra=""):
    s = f' stroke="{stroke}" stroke-width="1.5" stroke-linejoin="round"' if stroke else ""
    cls = themed(cls, stroke)
    return f'<path class="{cls}" d="{d}" fill="{fill}"{s}{extra}/>'


desk("long", 88, 56)
cubicle("deep", ch=108)
save("desks/desk/oval_desk_template.svg", 96, 64, [seat(48, 10), ell(48, 38, 47.25, 25.25, SURF, EDGE, "themeable-2", ' id="baseVisual"'), portrait(48, 9)])
save("desks/desk/arc_desk_template.svg", 176, 64, [seat(88, 14), shape("M10 41.1A156 156 0 0 0 166 41.1L148 9.9A120 120 0 0 1 28 9.9Z", SURF, stroke=EDGE, extra=' id="baseVisual"'), portrait(88, 12)])
long_l = ("M67 0.75H100.25Q103.25 0.75 103.25 3.75V100.25Q103.25 103.25 100.25 103.25H3.75Q0.75 103.25 0.75 100.25V67"
          "Q0.75 64 3.75 64H61Q64 64 64 61V3.75Q64 0.75 67 0.75Z")
save("desks/desk/cornerLong_desk_template.svg", 104, 104, [seat(53, 53, -45), shape(long_l, SURF, stroke=EDGE, extra=' id="baseVisual"'), portrait(51, 51)])

for n in (8, 10, 12):
    k = (n - 2) // 2
    w = 34 * k + 60
    cx, rx, ry = w / 2, w / 2 - 11, 25
    chairs = [chair(11, 36, 270), chair(w - 11, 36, 90)]
    for i in range(k):
        x = cx + 34 * (i - (k - 1) / 2)
        dy = ry * math.sqrt(1 - ((x - cx) / rx) ** 2)
        chairs += [chair(x, round(36 - dy - 1, 1), 0), chair(x, round(36 + dy + 1, 1), 180)]
    obj(f"tables/ovalTableChairs/chairs-{n:02d}", w, 72, [*chairs, ell(cx, 36, rx - 0.75, ry - 0.75)])


def hexagon(cx, cy, r):
    return "M" + "L".join(f"{cx + r * math.cos(math.radians(60 * k)):.1f} {cy + r * math.sin(math.radians(60 * k)):.1f}" for k in range(6)) + "Z"


obj("tables/table/50-hexagon", 64, 56, [shape(hexagon(32, 28, 31), LIGHT, "themeable", SURF)])
for n in (3, 6):
    obj(f"tables/hexTableChairs/chairs-{n:02d}", 96, 96, [*[chair(x, y, a) for x, y, a in ring(48, 48, 36, n)], shape(hexagon(48, 48, 31), LIGHT, "themeable", SURF)])
obj("tables/sideTable/20-square", 32, 32, [rect(1, 1, 30, 30, SURF, 4), rect(4, 4, 24, 24, LIGHT, 3, "themeable"),
                                           f'<rect class="neutral" x="10" y="10" width="12" height="12" rx="2" stroke="{EDGE}" stroke-width="1.5"/>'])

couch("slimTwo", 65, 2)
obj("seating/couch/95-slimSectional", 196, 136, [
    rect(0, 0, 196, 56, SURF, 6), rect(0, 0, 56, 136, SURF, 6),
    rect(9, 9, 178, 47, LIGHT, 3, "themeable"), rect(9, 9, 47, 118, LIGHT, 3, "themeable"),
    rect(55.25, 13, 1.5, 39, SURF, 0.75), rect(120.25, 13, 1.5, 39, SURF, 0.75), rect(13, 55.25, 39, 1.5, SURF, 0.75)])
obj("seating/banquette/u-06", 176, 120, [
    rect(0, 0, 176, 40, SURF, 6), rect(0, 0, 40, 120, SURF, 6), rect(136, 0, 40, 120, SURF, 6),
    rect(7, 7, 162, 33, LIGHT, 3, "themeable"), rect(7, 7, 33, 106, LIGHT, 3, "themeable"), rect(136, 7, 33, 106, LIGHT, 3, "themeable"),
    tabletop(52, 52, 72, 64)])
obj("seating/banquette/l-04", 120, 120, [
    rect(0, 0, 120, 40, SURF, 6), rect(0, 0, 40, 120, SURF, 6),
    rect(7, 7, 106, 33, LIGHT, 3, "themeable"), rect(7, 7, 33, 106, LIGHT, 3, "themeable"),
    tabletop(52, 52, 64, 64)])


def quarter(r2, r1):
    return f"M{110 - r2} 110A{r2} {r2} 0 0 1 110 {110 - r2}V{110 - r1}A{r1} {r1} 0 0 0 {110 - r1} 110Z"


seams = [f'<line class="neutral" x1="{110 - 77 * math.cos(math.radians(a)):.1f}" y1="{110 - 77 * math.sin(math.radians(a)):.1f}" '
         f'x2="{110 - 107 * math.cos(math.radians(a)):.1f}" y2="{110 - 107 * math.sin(math.radians(a)):.1f}" stroke="{EDGE}" stroke-width="1.5"/>' for a in (30, 60)]
obj("seating/bench/20-curved", 112, 112, [shape(quarter(108, 76), SURF), shape(quarter(105, 79), LIGHT, "themeable"), *seams])
obj("kitchen/counter/50-curved", 112, 112, [shape(quarter(108, 76), SURF), shape(quarter(105, 79), LIGHT, "themeable")])

obj("equipment/printerStation/20-wide", 80, 48, [
    rect(4, 4, 72, 40, LIGHT, 4, "themeable"), rect(10, 30, 36, 10, SURF, 2), rect(52, 8, 20, 32, SURF, 2),
    rect(14, 10, 28, 14, "#FAF8F2", 1.5, "accent-white"),
    *[f'<line class="neutral" x1="18" y1="{y}" x2="38" y2="{y}" stroke="{SURF}" stroke-width="1.5"/>' for y in (15, 19)]])


def basin(x):
    return (f'<rect class="accent-white" x="{x}" y="9" width="22" height="17" rx="4" fill="#FAF8F2" stroke="{EDGE}" stroke-width="1.5"/>'
            f'<circle class="neutral" cx="{x + 11}" cy="18" r="2" fill="{EDGE}"/>')


obj("kitchen/sink/20-double", 56, 32, [basin(4), basin(30), f'<circle class="neutral" cx="28" cy="6" r="2.5" fill="{EDGE}"/>',
                                        rect(26.75, 6, 2.5, 5, EDGE, 1, "neutral")])
dots = ((13, 12, "#C08256"), (25, 20, "#C6A24C"), (13, 28, "#5E9088"), (38, 12, "#5E9088"), (40, 27, "#C08256"))
obj("kitchen/vendingMachine/20-wide", 72, 48, [
    rect(0, 0, 72, 48, LIGHT, 5, "themeable"), rect(6, 5, 44, 30, "#625D52", 3, "accent-screen"),
    *[f'<circle class="accent-fixed" cx="{x}" cy="{y}" r="3.5" fill="{c}"/>' for x, y, c in dots],
    rect(6, 40, 44, 5, EDGE, 1.5, "neutral"), rect(56, 8, 10, 16, EDGE, 2, "neutral")])
obj("equipment/radiator/radiator", 96, 16, [rect(0, 0, 96, 16, SURF, 3), rect(3, 3, 90, 10, LIGHT, 2, "themeable"),
                                            *[f'<line class="neutral" x1="{x}" y1="4" x2="{x}" y2="12" stroke="{EDGE}" stroke-width="1.5"/>' for x in range(12, 90, 8)]])
obj("decor/lamp/floor", 32, 32, [f'<circle class="themeable themeable-2-stroke" cx="16" cy="16" r="14.25" fill="{LIGHT}" stroke="{SURF}" stroke-width="1.5"/>',
                                 '<circle class="accent-white" cx="16" cy="16" r="8" fill="#FAF8F2"/>', f'<circle class="neutral" cx="16" cy="16" r="2.5" fill="{EDGE}"/>'])

BG = '<rect class="icon-bg" x="1.5" y="1.5" width="45" height="45" rx="8" fill="#FFFFFF" stroke="#E5E0D5" stroke-width="1"/>'


def icon_file(path, marks):
    f = OUT / f"icons/{path}.svg"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text('<svg width="48" height="48" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">\n' + "\n".join([BG, *marks]) + "\n</svg>\n", encoding="utf-8")


icon_file("technical/iconElectrical", [f'<path class="tint tint-stroke" d="M27.5 7L12 27H21.5L19.5 41L36 20H26L27.5 7Z" fill="{EDGE}" stroke="{EDGE}" stroke-width="1.5" stroke-linejoin="round"/>'])
icon_file("support/iconJanitor", [
    f'<path class="tint" d="M9 25H29L27.4 39.4Q27.2 41 25.6 41H12.4Q10.8 41 10.6 39.4Z" fill="{EDGE}"/>',
    f'<path class="tint-stroke" d="M11 25A8 8 0 0 1 27 25" fill="none" stroke="{EDGE}" stroke-width="2"/>',
    f'<path class="tint-stroke" d="M38 7L34.5 32" stroke="{EDGE}" stroke-width="2.5" stroke-linecap="round"/>',
    f'<path class="tint" d="M30 32H39Q40.5 32 40.5 33.5V41H28.5V33.5Q28.5 32 30 32ZM32 36V41H33.5V36ZM35.5 36V41H37V36Z" fill-rule="evenodd" fill="{EDGE}"/>'])
print("pieces drawn in", OUT)
