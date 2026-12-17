"""Write a built map in another file format: export_map.py <map folder> <format>.

Each format is a module in tools/exports/ with an EXTENSION and an export(shell, library, style) that
returns the file's text. Add a module there to support another app.
"""
import importlib
import json
import sys
from pathlib import Path

from common import load_style, map_folder, read_plan

FORMATS = sorted(p.stem for p in (Path(__file__).parent / "exports").glob("*.py") if not p.stem.startswith("_"))


def export(folder, name, style=None):
    if name not in FORMATS:
        raise SystemExit(f'no export format "{name}". Formats: {", ".join(FORMATS)}')
    if not (folder / "map.json").exists():
        raise SystemExit(f"{folder.name}: no map.json yet; build it first")
    style = style or load_style(read_plan(folder))
    module = importlib.import_module(f"exports.{name}")
    shell = json.loads((folder / "map.json").read_text(encoding="utf-8"))
    out = folder / f"map.{module.EXTENSION}"
    out.write_text(module.export(shell, style.library(), style), encoding="utf-8", newline="\n")
    print(f"wrote {out}")
    return out


if __name__ == "__main__":
    export(map_folder(sys.argv[1]), sys.argv[2])
