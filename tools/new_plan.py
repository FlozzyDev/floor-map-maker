"""Write the starter plan.json for a new map folder."""
import json
import sys

from PIL import Image

from common import load_style, map_folder

folder = map_folder(sys.argv[1])
image = sys.argv[2]
style = load_style()
with Image.open(folder / image) as im:
    size = list(im.size)

# null values are for the tracer to fill in; the build refuses a plan that still has them
plan = {
    "style": style.name,
    "image": image,
    "image_size": size,
    "desk_width": None,
    "desk_template": style["desk_template"],
    "expected_seats": None,
    "count_note": "",
    "wall_thickness": {"exterior": None, "interior": None},
    "door_lengths": {"small": None, "medium": None, "large": None},
    "sizes": {},
    "walls": [],
    "doors": [],
    "openings": [],
    "windows": [],
    "rooms": [],
    "counters": [],
    "stairs": [],
    "fillers": [],
    "desk_blocks": [],
    "desks": [],
    "objects": [],
    "icons": [],
    "missing": [],
}
(folder / "plan.json").write_text(json.dumps(plan, indent=1) + "\n", encoding="utf-8")
print(f"made maps/{folder.name}: {image} {size[0]} x {size[1]} px, plan.json in the {style.name} style")
