"""List the style's library: list_templates.py [space|object|icon]"""
import sys

from common import load_style

kind = sys.argv[1] if len(sys.argv) > 1 else None
for t in load_style().library().values():
    if kind in (None, t["kind"]):
        flag = "  reservable" if t["kind"] == "object" and t.get("reservableOption") else ""
        print(f'{t["kind"]:7}{t["id"]:34}{t["width"]:.0f} x {t["height"]:.0f}{flag}')
