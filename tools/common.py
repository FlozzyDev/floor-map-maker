"""Where things live, and the style a map is built in."""
import json
import math
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STYLES = ROOT / "styles"
DEFAULT_STYLE = "office"


class Style:
    """A style folder: style.json, plus the library its index names. Library "file" paths are relative to the folder."""

    def __init__(self, name, root=STYLES):
        self.name = name
        self.dir = Path(root) / name
        file = self.dir / "style.json"
        if not file.exists():
            known = ", ".join(sorted(p.name for p in Path(root).iterdir() if (p / "style.json").exists()))
            raise SystemExit(f'no style "{name}" (styles/{name}/style.json). Styles here: {known}')
        self.settings = json.loads(file.read_text(encoding="utf-8"))
        self.index = self.dir / self.settings.get("library", "library/index.json")

    def __getitem__(self, key):
        return self.settings[key]

    def get(self, key, default=None):
        return self.settings.get(key, default)

    def library(self):
        if not self.index.exists():
            raise SystemExit(f"library not found: {self.index}")
        return {it["id"]: it for it in json.loads(self.index.read_text(encoding="utf-8"))}

    def floor_keys(self):
        return [f"{kind}.{variant}" for kind, variants in self["floors"].items() for variant in variants]


def style_name(plan=None):
    """The plan's "style", else the MAP_STYLE variable, else the default."""
    return (plan or {}).get("style") or os.environ.get("MAP_STYLE") or DEFAULT_STYLE


def load_style(plan=None):
    return Style(style_name(plan))


def read_plan(folder):
    file = folder / "plan.json"
    if not file.exists():
        raise SystemExit(f"no plan: {file}")
    return json.loads(file.read_text(encoding="utf-8"))


def map_folder(name):
    """lobby -> maps/lobby; a name with a slash is a path, from the repo root unless absolute (examples/fp_1)."""
    folder = Path(name) if Path(name).is_absolute() else ROOT / name if "/" in name else ROOT / "maps" / name
    if not folder.is_dir():
        raise SystemExit(f"no such map folder: {folder}")
    return folder


def seat_points(item, template, sizes):
    """Where each seat node of an item sits, in map pixels."""
    k = (item.get("size") or sizes[item["template"]])[0] / template["width"]
    a = math.radians(item.get("rotation", 0))
    points = []
    for ax, ay in template.get("nodeAnchors", [[0, 0]]):
        if item.get("flip"):
            ax = -ax
        points.append((item["x"] + (ax * math.cos(a) - ay * math.sin(a)) * k, item["y"] + (ax * math.sin(a) + ay * math.cos(a)) * k))
    return points
