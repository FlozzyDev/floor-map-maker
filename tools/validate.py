"""Checks on a plan before it is built, and on the map before it is written."""
from pathlib import Path

PLAN_KEYS = {
    "image", "image_size", "desk_width", "desk_template", "scale", "scale_reason", "measured_note",
    "expected_seats", "count_note", "wall_thickness", "door_lengths", "walls", "doors", "openings",
    "windows", "rooms", "sizes", "desk_blocks", "desks", "objects", "counters", "stairs", "fillers",
    "icons", "floor", "missing", "style",
}
IGNORED = {"node_size": "node sizes are set by the style", "icon_size": "icon sizes are set by the style"}


def is_point(p):
    return isinstance(p, (list, tuple)) and len(p) == 2 and all(isinstance(v, (int, float)) for v in p)


def check_plan(plan, folder, library, style):
    """Stops with every error found; returns the warnings."""
    errors, warnings = [], []

    image = plan.get("image")
    size = plan.get("image_size")
    if not isinstance(image, str) or not image:
        errors.append('"image" must be the file name of the plan picture in this folder')
    if not (is_point(size) and size[0] > 0 and size[1] > 0):
        errors.append('"image_size" must be [width, height] of the picture in pixels')
    elif isinstance(image, str) and image:
        source = folder / Path(image).name
        if not source.exists():
            errors.append(f"picture not found: {source}")
        else:
            from PIL import Image
            with Image.open(source) as im:
                if list(im.size) != list(size):
                    errors.append(f'"image_size" is {list(size)} but {source.name} is {list(im.size)}')

    width, scale = plan.get("desk_width"), plan.get("scale")
    if isinstance(width, (int, float)) and width > 0:
        tid = plan.get("desk_template", style["desk_template"])
        if tid not in library or library[tid]["kind"] != "space":
            errors.append(f'"desk_template" {tid} is not a desk in the library')
        if scale is not None:
            warnings.append('"scale" is ignored because "desk_width" is set')
    elif not (isinstance(scale, (int, float)) and scale > 0):
        errors.append('scale is not set: put the width of the most common desk, in image pixels, in "desk_width" '
                      '(and its library piece in "desk_template"), or set "scale" (map pixels per image pixel)')

    for key, names in (("wall_thickness", ("exterior", "interior")), ("door_lengths", ("small", "medium", "large"))):
        for name in names:
            value = plan.get(key, {}).get(name, 1)
            if not (isinstance(value, (int, float)) and value > 0):
                errors.append(f'"{key}.{name}" is not set: measure it on the picture, in image pixels')
    seats = plan.get("expected_seats")
    if seats is not None and not (isinstance(seats, int) and seats >= 0):
        errors.append('"expected_seats" must be a whole number')

    walls = plan.get("walls")
    if not isinstance(walls, list) or not walls:
        errors.append('"walls" is empty')
        walls = []
    exterior = 0
    for n, wall in enumerate(walls, 1):
        points = wall.get("points") if isinstance(wall, dict) else None
        if not isinstance(wall, dict) or wall.get("type") not in ("exterior", "interior"):
            errors.append(f'wall {n}: "type" must be exterior or interior')
        if not isinstance(points, list) or len(points) < 2 or not all(is_point(p) for p in points):
            errors.append(f'wall {n}: "points" must be two or more [x, y] pairs')
            continue
        if wall.get("type") == "exterior":
            exterior += 1
            if list(points[0]) != list(points[-1]):
                warnings.append(f"wall {n}: the exterior wall is not closed (first point is not repeated last)")
        if is_point(size):
            out = [p for p in points if not (0 <= p[0] <= size[0] and 0 <= p[1] <= size[1])]
            if out:
                warnings.append(f"wall {n}: {len(out)} points lie outside the picture")
    if walls and exterior == 0:
        errors.append("no exterior wall: the exterior wall is also the floor outline")
    if exterior > 1:
        warnings.append(f"{exterior} exterior walls: the floor outline joins them into one polygon")

    for n, door in enumerate(plan.get("doors", []), 1):
        if not is_point(door.get("at")):
            errors.append(f'door {n}: "at" must be [x, y]')
        if door.get("size", "medium") not in ("small", "medium", "large"):
            errors.append(f'door {n}: "size" must be small, medium or large')
    for n, room in enumerate(plan.get("rooms", []), 1):
        name = room.get("name") or f"room {n}"
        if not room.get("name"):
            errors.append(f'room {n}: "name" is missing')
        if room.get("category") not in style["zones"]:
            errors.append(f'{name}: "category" must be one of {", ".join(style["zones"])}')
        if "polygon" not in room and not (isinstance(room.get("rect"), list) and len(room["rect"]) == 4):
            errors.append(f'{name}: needs "rect": [x1, y1, x2, y2] or "polygon"')
    for key in ("desks", "objects", "icons"):
        for n, item in enumerate(plan.get(key, []), 1):
            if not isinstance(item.get("template"), str):
                errors.append(f'{key} {n}: "template" is missing')
            if not is_point(item.get("at")):
                errors.append(f'{key} {n}: "at" must be [x, y]')
            if key == "icons" and item.get("size", "item") not in ("item", "room", "large"):
                errors.append(f'icons {n}: "size" must be item, room or large')

    floor = plan.get("floor")
    if floor is not None and floor not in style.floor_keys():
        errors.append(f'"floor" {floor} is not one of {", ".join(style.floor_keys())}')

    for key in plan:
        if key in IGNORED:
            warnings.append(f'"{key}" is ignored: {IGNORED[key]}')
        elif key not in PLAN_KEYS:
            warnings.append(f'unknown field "{key}" is ignored')

    if errors:
        raise SystemExit(f"{folder.name}: plan.json has {len(errors)} problems\n  " + "\n  ".join(errors))
    return warnings


def check_map(shell, library):
    """The checks the booking app makes when it imports a map file."""
    problems = []
    for item in shell["items"]:
        t = library.get(item["template"])
        if not t or t["kind"] == "icon":
            problems.append(f'{item["id"]}: unknown template "{item["template"]}"')
        elif item["reservable"] and t["kind"] == "object" and not t.get("reservableOption"):
            problems.append(f'{item["id"]}: template "{item["template"]}" cannot be reservable')
        elif t["kind"] == "space" and not t.get("spaceType"):
            problems.append(f'{item["id"]}: template "{item["template"]}" has no space type')
    for icon in shell["icons"]:
        if library.get(icon["template"], {}).get("kind") != "icon":
            problems.append(f'{icon["id"]}: unknown icon template "{icon["template"]}"')
    return problems
