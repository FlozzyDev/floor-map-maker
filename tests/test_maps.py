"""Run from the repo root: python -m unittest discover tests"""
import contextlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from build_map import build  # noqa: E402
from check_map import check  # noqa: E402
from common import Style, seat_points  # noqa: E402
from export_map import export  # noqa: E402
from render_map import render  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"
OFFICE = Style("office")
MINI = Style("mini", root=FIXTURES / "styles")


def quiet(fn, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*args, **kwargs)


class Folder:
    """A copy of a map folder in a temporary directory, so a build never writes into the repo."""

    def __init__(self, source, plan=None):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / Path(source).name
        shutil.copytree(source, self.path, ignore=shutil.ignore_patterns("map.*", "background.png", "check.png", "compare.png", "work"))
        if plan is not None:
            (self.path / "plan.json").write_text(json.dumps(plan), encoding="utf-8")

    def plan(self):
        return json.loads((self.path / "plan.json").read_text(encoding="utf-8"))

    def __enter__(self):
        return self.path

    def __exit__(self, *exc):
        self.tmp.cleanup()


def edited(source, change):
    """A copy of a fixture with its plan changed by `change`."""
    plan = json.loads((Path(source) / "plan.json").read_text(encoding="utf-8"))
    change(plan)
    return Folder(source, plan)


class Examples(unittest.TestCase):
    def test_each_example_rebuilds_to_its_map(self):
        for folder in sorted((ROOT / "examples").iterdir()):
            with self.subTest(folder.name), Folder(folder) as copy:
                got = quiet(build, copy)
                want = json.loads((folder / "map.json").read_text(encoding="utf-8"))
                self.assertEqual(got, want)
                self.assertEqual(got["format"], "shell-map/1.0")

    def test_every_feature_builds_as_before(self):
        with Folder(FIXTURES / "features") as copy:
            got = quiet(build, copy)
            self.assertEqual(got, json.loads((FIXTURES / "features" / "expected-map.json").read_text(encoding="utf-8")))
            page = quiet(render, copy)
            page = re.sub(r'href="[^"]*?/library/', 'href="STYLE/library/', page)
            self.assertEqual(page, (FIXTURES / "features" / "expected-map.html").read_text(encoding="utf-8"))

    def test_the_features_plan_uses_every_feature(self):
        plan = json.loads((FIXTURES / "features" / "plan.json").read_text(encoding="utf-8"))
        self.assertEqual({s["kind"] for s in plan["stairs"]}, {"switchback", "straight", "curved", "spiral"})
        self.assertEqual({c["kind"] for c in plan["counters"]}, {"counter", "cabinet", "panel"})
        self.assertEqual({r["category"] for r in plan["rooms"]}, set(OFFICE["zones"]))
        desks = {d["template"] for d in plan["desks"]}
        self.assertTrue({"cubicle/row-04", "cubicle/pack-08", "cubicle/pinwheel"} <= desks)
        for key in ("openings", "fillers", "desk_blocks", "sizes", "missing", "floor"):
            self.assertTrue(plan[key], key)


class Building(unittest.TestCase):
    def test_a_row_and_a_pack_become_single_cubicles(self):
        with Folder(FIXTURES / "features") as copy:
            items = quiet(build, copy)["items"]
        cubicles = [i for i in items if i["template"].startswith("cubicle/")]
        self.assertEqual(len(cubicles), 4 + 8 + 4)
        self.assertEqual({i["template"] for i in cubicles}, {"cubicle/single"})
        labels = [label for i in items for label in i.get("labels", [])]
        self.assertEqual(len(labels), len(set(labels)))

    def test_an_unreservable_desk_is_kept_but_not_bookable(self):
        with Folder(FIXTURES / "features") as copy:
            items = quiet(build, copy)["items"]
        desk = next(i for i in items if i["template"] == "desk/standard")
        self.assertIsNone(desk["reservable"])
        self.assertTrue(desk["flip"])
        self.assertNotIn("unreservable", desk)

    def test_bookable_furniture_carries_its_label_and_slots(self):
        with Folder(FIXTURES / "features") as copy:
            items = {i["template"]: i for i in quiet(build, copy)["items"]}
        self.assertEqual(items["couch/small"]["reservable"], {"mode": "single"})
        self.assertEqual(items["couch/small"]["labels"], ["Couch 1"])
        self.assertEqual(items["table/round"]["reservable"], {"mode": "multi", "slots": 4})

    def test_icon_tiers(self):
        with Folder(FIXTURES / "features") as copy:
            icons = {i["name"]: i for i in quiet(build, copy)["icons"]}
        self.assertEqual(icons["Printer"]["tier"], "item")
        self.assertEqual(icons["Break Room"]["tier"], "large")
        self.assertEqual(icons["Elevator"]["tier"], "item")
        self.assertEqual(icons["Restroom"]["tier"], "room")

    def test_an_opening_cuts_its_wall(self):
        with Folder(FIXTURES / "features") as copy:
            plan_less = edited(FIXTURES / "features", lambda p: p.update(openings=[]))
            with plan_less as without:
                cut = len(quiet(build, copy)["foundation"]["edges"])
                whole = len(quiet(build, without)["foundation"]["edges"])
        self.assertEqual(cut, whole + 1)

    def test_rugs_are_drawn_first(self):
        with Folder(FIXTURES / "features") as copy:
            items = quiet(build, copy)["items"]
        self.assertEqual(items[0]["template"], "rug/large")

    def test_the_check_picture_marks_every_bookable_seat(self):
        with Folder(FIXTURES / "features") as copy:
            shell = quiet(build, copy)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                check(copy)
            self.assertTrue((copy / "check.png").exists())
        library = OFFICE.library()
        seats = sum(len(seat_points(i, library[i["template"]], shell["sizes"])) for i in shell["items"] if i["reservable"])
        self.assertIn(f"{seats} seats marked", out.getvalue())


class Refusals(unittest.TestCase):
    def refused(self, change, message):
        with edited(FIXTURES / "features", change) as folder:
            with self.assertRaises(SystemExit) as caught:
                quiet(build, folder)
        self.assertIn(message, str(caught.exception))

    def test_no_scale(self):
        self.refused(lambda p: p.pop("desk_width"), "scale is not set")

    def test_wrong_picture_size(self):
        self.refused(lambda p: p.update(image_size=[100, 100]), '"image_size" is [100, 100]')

    def test_unknown_zone_category(self):
        self.refused(lambda p: p["rooms"][0].update(category="lobby"), '"category" must be one of room, office, aoi')

    def test_unknown_floor(self):
        self.refused(lambda p: p.update(floor="marble.white"), '"floor" marble.white is not one of')

    def test_seat_count_differs(self):
        self.refused(lambda p: p.update(expected_seats=5), "22 seats placed, 5 counted")

    def test_desks_too_close(self):
        self.refused(lambda p: p["desk_blocks"][0].update(xs=[60, 101]), "px apart; desks need at least 4")

    def test_furniture_inside_an_office(self):
        self.refused(lambda p: p["objects"].append({"template": "chair/standard", "at": [300, 200]}), "sits inside Office A")

    def test_unknown_template(self):
        self.refused(lambda p: p["objects"].append({"template": "piano/grand", "at": [700, 700]}), "piano/grand is not an object")

    def test_furniture_that_cannot_be_booked(self):
        self.refused(lambda p: p["objects"].append({"template": "rug/round", "at": [700, 700], "reservable": {"mode": "single"}}),
                     "rug/round has no reservable toggle")

    def test_no_exterior_wall(self):
        self.refused(lambda p: p.update(walls=[w for w in p["walls"] if w["type"] != "exterior"]), "no exterior wall")


class Warnings(unittest.TestCase):
    def test_warnings_are_printed_not_fatal(self):
        def change(p):
            p["wall_thickness"] = {"exterior": 40, "interior": 4}
            p["node_size"] = 30
            p.pop("expected_seats")
        with edited(FIXTURES / "features", change) as folder:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                build(folder)
        text = out.getvalue()
        self.assertIn("exterior wall thickness 80 px is outside 4 to 64", text)
        self.assertIn('"node_size" is ignored', text)
        self.assertIn("expected_seats is not set", text)


class Styles(unittest.TestCase):
    def mini_plan(self):
        return {
            "style": "mini", "image": "features.png", "image_size": [1200, 900], "desk_width": 30, "expected_seats": 3,
            "wall_thickness": {"exterior": 6, "interior": 3},
            "door_lengths": {"small": 10, "medium": 14, "large": 18},
            "walls": [{"type": "exterior", "points": [[20, 20], [1180, 20], [1180, 880], [20, 880], [20, 20]]},
                      {"type": "interior", "points": [[600, 20], [600, 880]]}],
            "doors": [{"at": [600, 300]}],
            "rooms": [{"name": "Library", "category": "quiet", "rect": [600, 20, 1180, 880]},
                      {"name": "Open Area", "category": "area", "rect": [20, 20, 600, 880]}],
            "desks": [{"template": "pod/standard", "at": [100, 100]}, {"template": "pod/standard", "at": [200, 100]}],
            "objects": [{"template": "plant/plant", "at": [300, 300], "reservable": {"mode": "multi", "slots": 3}, "label": "Plant bench"}],
            "icons": [{"template": "icon/exit", "name": "Exit", "at": [100, 800]}],
        }

    def test_a_room_takes_its_capacity_from_the_plan_and_the_style_fills_the_rest(self):
        plan = json.loads((FIXTURES / "features" / "plan.json").read_text(encoding="utf-8"))
        rooms = {r["category"]: r for r in plan["rooms"]}
        default = OFFICE["zones"]["room"]["capacity"]
        with Folder(FIXTURES / "features", plan) as folder:
            self.assertEqual(next(s for s in quiet(build, folder)["sections"] if s["category"] == "room")["capacity"], default)
        rooms["room"]["capacity"] = 10
        rooms["aoi"]["capacity"] = 5
        with Folder(FIXTURES / "features", plan) as folder:
            by_kind = {s["category"]: s["capacity"] for s in quiet(build, folder)["sections"]}
        self.assertEqual((by_kind["room"], by_kind["aoi"]), (10, None))
        rooms["room"]["capacity"] = 0
        with Folder(FIXTURES / "features", plan) as folder, self.assertRaises(SystemExit):
            quiet(build, folder)

    def test_another_style_builds_with_its_own_library_and_rules(self):
        with Folder(FIXTURES / "features", self.mini_plan()) as folder:
            shell = quiet(build, folder, MINI)
            page = quiet(render, folder, MINI)
        self.assertEqual(shell["format"], "mini-map/1")
        self.assertEqual(shell["floorTextureKey"], "porcelain.white")
        self.assertEqual(shell["nodeSize"], {"single": 20, "multi": 30})
        self.assertEqual(shell["iconSize"], {"item": 30, "room": 50, "large": 70})
        self.assertEqual(shell["doorLengths"]["medium"], 28)
        self.assertEqual([i.get("labels") for i in shell["items"][:2]], [["S1"], ["S2"]])
        self.assertEqual({s["name"]: s["capacity"] for s in shell["sections"]}, {"Library": 4, "Open Area": None})
        self.assertEqual(shell["icons"][0]["tier"], "item")
        self.assertEqual(shell["foundation"]["strokeColor"], "#333333")
        for colour in ("#333333", "#FF0000", "#654321", "#123456", "#FAFAFA", "Georgia, serif", ">Quiet Room<"):
            self.assertIn(colour, page)
        for office_only in ("#CFC2AB", "Nunito", "Meeting Room"):
            self.assertNotIn(office_only, page)

    def test_a_style_rule_is_enforced(self):
        plan = self.mini_plan()
        plan["objects"].append({"template": "plant/plant", "at": [900, 400]})
        with Folder(FIXTURES / "features", plan) as folder:
            with self.assertRaises(SystemExit) as caught:
                quiet(build, folder, MINI)
        self.assertIn("a quiet room is a zone and holds no furniture", str(caught.exception))
        plan = self.mini_plan()
        plan["desks"][1]["at"] = [133, 100]
        with Folder(FIXTURES / "features", plan) as folder:
            with self.assertRaises(SystemExit) as caught:
                quiet(build, folder, MINI)
        self.assertIn("desks need at least 10", str(caught.exception))

    def test_a_plan_names_its_style(self):
        with Folder(FIXTURES / "features", self.mini_plan()) as folder:
            with self.assertRaises(SystemExit) as caught:
                quiet(build, folder)
        self.assertIn('no style "mini"', str(caught.exception))

    def test_the_office_style_names_every_zone_the_app_knows(self):
        self.assertEqual(set(OFFICE["zones"]), {"room", "office", "aoi"})
        self.assertEqual(OFFICE["format"], "shell-map/1.0")


class Exports(unittest.TestCase):
    def test_geojson(self):
        with Folder(FIXTURES / "features") as folder:
            shell = quiet(build, folder)
            out = quiet(export, folder, "geojson")
            data = json.loads(out.read_text(encoding="utf-8"))
        kinds = {}
        for f in data["features"]:
            kinds[f["properties"]["kind"]] = kinds.get(f["properties"]["kind"], 0) + 1
        self.assertEqual(kinds["zone"], len(shell["sections"]))
        self.assertEqual(kinds["item"], len(shell["items"]))
        self.assertEqual(kinds["seat"], 21)
        self.assertEqual(kinds["wall"], len(shell["foundation"]["edges"]))
        floor = next(f for f in data["features"] if f["properties"]["kind"] == "floor")
        ring = floor["geometry"]["coordinates"][0]
        self.assertEqual(ring[0], ring[-1])

    def test_unknown_format(self):
        with Folder(FIXTURES / "features") as folder:
            quiet(build, folder)
            with self.assertRaises(SystemExit) as caught:
                export(folder, "dwg")
        self.assertIn('no export format "dwg"', str(caught.exception))


class Library(unittest.TestCase):
    def test_the_index_rebuilds_from_the_art(self):
        for style in (OFFICE, MINI):
            with self.subTest(style.name), tempfile.TemporaryDirectory() as tmp:
                copy = Path(tmp) / style.name
                shutil.copytree(style.dir, copy)
                subprocess.run([sys.executable, str(ROOT / "tools" / "build_index.py"), str(copy)], check=True, capture_output=True)
                self.assertEqual(json.loads((copy / "library" / "index.json").read_text(encoding="utf-8")), list(style.library().values()))

    def test_the_drawn_pieces_match_the_library(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, str(ROOT / "tools" / "draw_pieces.py"), tmp], check=True, capture_output=True)
            drawn = sorted(Path(tmp).rglob("*.svg"))
            self.assertGreater(len(drawn), 60)
            for f in drawn:
                kept = OFFICE.dir / "library" / "proposed" / f.relative_to(tmp)
                self.assertEqual(f.read_text(encoding="utf-8"), kept.read_text(encoding="utf-8").replace("\r\n", "\n"), str(kept))

    def test_every_library_file_exists(self):
        for style in (OFFICE, MINI):
            for t in style.library().values():
                self.assertTrue((style.dir / t["file"]).exists(), t["file"])


def bash():
    return shutil.which("bash")


@unittest.skipUnless(bash(), "needs bash")
class Commands(unittest.TestCase):
    def run_map(self, *args, env=None):
        return subprocess.run([bash(), str(ROOT / "map"), *args], capture_output=True, text=True, cwd=ROOT, env=env)

    def test_help(self):
        out = self.run_map()
        self.assertEqual(out.returncode, 0)
        self.assertIn("./map new <name> <picture>", out.stdout)

    def test_styles_and_templates(self):
        self.assertIn("office", self.run_map("styles").stdout.split())
        out = self.run_map("templates", "space")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("desk/wide", out.stdout)
        self.assertNotIn("icon/", out.stdout)

    def test_new_writes_a_starter_plan(self):
        name = "test-new-plan"
        folder = ROOT / "maps" / name
        shutil.rmtree(folder, ignore_errors=True)
        try:
            out = self.run_map("new", name, (FIXTURES / "features" / "features.png").as_posix())
            self.assertEqual(out.returncode, 0, out.stderr)
            plan = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
            self.assertEqual(plan["style"], "office")
            self.assertEqual(plan["image_size"], [1200, 900])
            self.assertIsNone(plan["desk_width"])
            out = self.run_map("build", name)
            self.assertNotEqual(out.returncode, 0)
            self.assertIn("scale is not set", out.stderr + out.stdout)
            self.assertNotEqual(self.run_map("new", name, (FIXTURES / "features" / "features.png").as_posix()).returncode, 0)
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def test_unknown_command(self):
        out = self.run_map("draw")
        self.assertEqual(out.returncode, 1)
        self.assertIn("unknown command: draw", out.stderr)


if __name__ == "__main__":
    unittest.main()
