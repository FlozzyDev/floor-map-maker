"""The preview's own logic. Claude Code is never started: a stand-in script plays its part."""
import json
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import preview  # noqa: E402
from build_map import build  # noqa: E402
from test_maps import FIXTURES, Folder, quiet  # noqa: E402

# Plays Claude Code: reads the request, sets the first room's name in the plan it is told to edit, reports in the same stream format.
STAND_IN = """
import json, re, sys
ask = sys.stdin.read()
plan = re.search(r"Edit only (\\S+)/plan.json", ask)
print(json.dumps({"type": "system", "subtype": "init", "session_id": "s-1"}), flush=True)
if plan and "rename" in ask:
    path = plan.group(1) + "/plan.json"
    data = json.load(open(path, encoding="utf-8"))
    data["rooms"][0]["name"] = "Renamed"
    json.dump(data, open(path, "w", encoding="utf-8"))
    print(json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Edit", "input": {"file_path": path}}]}}), flush=True)
print(json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "Done."}]}}), flush=True)
"""


class Stand:
    """A map folder under the repo (the preview only serves folders inside it) and a preview whose claude is the stand-in."""

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT / "tests")
        self.path = Path(self.tmp.name) / "features"
        shutil.copytree(FIXTURES / "features", self.path, ignore=shutil.ignore_patterns("expected-*"))
        quiet(build, self.path)
        script = Path(self.tmp.name) / "stand_in.py"
        script.write_text(STAND_IN, encoding="utf-8")
        self.preview = preview.Preview(self.path.relative_to(ROOT).as_posix(), claude=sys.executable)
        self.script = script
        return self

    def __exit__(self, *exc):
        self.tmp.cleanup()


class Pieces(unittest.TestCase):
    def setUp(self):
        with Folder(FIXTURES / "features") as folder:
            self.map = quiet(build, folder)

    def test_every_item_room_door_and_window_can_be_pointed_at(self):
        found = preview.pieces(self.map)
        self.assertEqual(len(found), sum(len(self.map[k]) for k in ("items", "icons", "sections", "doors", "windows", "counters")))
        self.assertEqual(len({p["id"] for p in found}), len(found))
        for p in found:
            self.assertGreaterEqual(len(p["outline"]), 4)

    def test_a_box_holds_the_pieces_whose_centre_is_in_it_whichever_way_it_was_dragged(self):
        found = preview.pieces(self.map)
        item = next(p for p in found if p["kind"] == "item")
        x, y = item["at"]
        self.assertIn(item, preview.in_box(found, [x - 5, y - 5, x + 5, y + 5]))
        self.assertIn(item, preview.in_box(found, [x + 5, y + 5, x - 5, y - 5]))
        self.assertNotIn(item, preview.in_box(found, [x + 6, y + 6, x + 60, y + 60]))

    def test_a_turned_piece_keeps_its_size(self):
        box = preview.turned_box(100, 100, 40, 20, 90)
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        self.assertEqual((max(xs) - min(xs), max(ys) - min(ys)), (20, 40))

    def test_the_request_gives_the_area_and_its_pieces_in_image_pixels(self):
        k = self.map["source"]["scale"]
        item = self.map["items"][0]
        box = [item["x"] - 10, item["y"] - 10, item["x"] + 10, item["y"] + 10]
        text = preview.request_text("demo", "maps/demo", " turn it round ", box, self.map)
        self.assertIn("Request: turn it round", text)
        self.assertIn("Edit only maps/demo/plan.json", text)
        self.assertIn(f"{item['id']} {item['template']}", text)
        self.assertIn(f"at {round(item['x'] / k)},{round(item['y'] / k)}", text)
        self.assertIn(f"./map grid demo 20 {round(box[0] / k)} {round(box[1] / k)}", text)

    def test_a_later_message_does_not_repeat_the_rules_and_says_when_a_change_was_undone(self):
        text = preview.request_text("demo", "maps/demo", "again", None, self.map, undone=True, first=False)
        self.assertNotIn("Edit only", text)
        self.assertIn("pressed Undo", text)
        self.assertNotIn("marked an area", text)

    def test_only_the_map_folder_and_the_map_commands_are_allowed(self):
        tools = preview.allowed_tools("maps/demo")
        self.assertIn("Edit(maps/demo/**)", tools)
        self.assertEqual([t for t in tools if t.startswith("Bash")], [t for t in tools if t.startswith("Bash(./map ")])
        self.assertFalse({"Bash", "Edit", "Write", "WebFetch"} & set(tools))

    def test_stream_lines_become_short_lines(self):
        said = list(preview.lines_from({"type": "assistant", "message": {"content": [
            {"type": "text", "text": " Moved it. "},
            {"type": "tool_use", "name": "Bash", "input": {"command": "./map build demo"}},
            {"type": "tool_use", "name": "Edit", "input": {"file_path": str(ROOT / "maps" / "demo" / "plan.json")}}]}}))
        self.assertEqual(said, [{"kind": "say", "text": "Moved it."}, {"kind": "run", "text": "./map build demo"},
                                {"kind": "do", "text": "edit maps/demo/plan.json"}])
        long = {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "./map build demo\nsecond line"}}]}}
        self.assertEqual(list(preview.lines_from(long)), [{"kind": "run", "text": "./map build demo ..."}])
        failed = {"type": "user", "message": {"content": [{"type": "tool_result", "is_error": True, "content": "refused\n\nsecond"}]}}
        self.assertEqual(list(preview.lines_from(failed)), [{"kind": "out", "text": "refused\nsecond"}])
        self.assertEqual(list(preview.lines_from({"type": "user", "message": {"content": [{"type": "tool_result", "content": "fine"}]}})), [])
        refused = {"type": "user", "message": {"content": [{"type": "tool_result", "is_error": True,
                   "content": "This Bash command contains multiple operations. The following part requires approval: python -c ..."}]}}
        self.assertEqual(list(preview.lines_from(refused)), [{"kind": "out", "text": "not run: the preview only lets Claude Code run ./map commands"}])


class AskAndUndo(unittest.TestCase):
    def run_ask(self, stand, text):
        real = preview.subprocess.Popen
        preview.subprocess.Popen = lambda command, **kw: real([sys.executable, str(stand.script)], **kw)
        try:
            return list(stand.preview.ask(text, None))
        finally:
            preview.subprocess.Popen = real

    def test_a_change_is_built_kept_for_undo_and_undone(self):
        with Stand() as stand:
            p = stand.preview
            before = p.plan.read_bytes()
            lines = self.run_ask(stand, "rename the first room")
            self.assertEqual(lines[-1], {"kind": "done", "changed": True})
            self.assertIn({"kind": "say", "text": "Done."}, lines)
            self.assertEqual(p.session, "s-1")
            state = p.state()
            self.assertEqual(state["undo"], 1)
            self.assertIn('office "Renamed"', [x["label"] for x in state["pieces"]])
            self.assertIn(">Renamed<", state["svg"])
            self.assertIn('href="/style/', state["svg"])
            self.assertIn("Renamed", p.download("json")[1].decode("utf-8"))
            self.assertTrue(p.undo())
            self.assertEqual(p.plan.read_bytes(), before)
            self.assertNotIn("Renamed", p.download("json")[1].decode("utf-8"))
            self.assertEqual(p.state()["undo"], 0)
            self.assertNotIn(">Renamed<", p.state()["svg"])
            self.assertFalse(p.undo())

    def test_a_request_that_changes_nothing_leaves_nothing_to_undo(self):
        with Stand() as stand:
            lines = self.run_ask(stand, "what is on the map?")
            self.assertEqual(lines[-1], {"kind": "done", "changed": False})
            self.assertEqual(stand.preview.state()["undo"], 0)

    def test_the_model_is_sonnet_unless_set_and_default_passes_none(self):
        calls = []
        real = preview.subprocess.Popen

        def fake(command, **kw):
            calls.append(command)
            return real([sys.executable, str(stand.script)], **kw)

        preview.subprocess.Popen = fake
        try:
            with Stand() as stand:
                self.assertEqual(stand.preview.model, "sonnet")
                list(stand.preview.ask("what is here?", None))
                stand.preview.model, stand.preview.session = "default", None
                list(stand.preview.ask("what is here?", None))
        finally:
            preview.subprocess.Popen = real
        self.assertEqual(calls[0][calls[0].index("--model") + 1], "sonnet")
        self.assertNotIn("--model", calls[1])

    def test_without_claude_the_chat_says_so(self):
        with Stand() as stand:
            stand.preview.claude = None
            lines = list(stand.preview.ask("anything", None))
            self.assertEqual(lines[0]["kind"], "error")
            self.assertFalse(stand.preview.state()["claude"])


class Server(unittest.TestCase):
    def test_only_the_local_page_with_its_token_may_change_anything(self):
        with Stand() as stand:
            server = ThreadingHTTPServer(("127.0.0.1", 0), None)
            port = server.server_address[1]
            server.RequestHandlerClass = preview.handler(stand.preview, port)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{port}"

            def get(path, **headers):
                return urllib.request.urlopen(urllib.request.Request(base + path, headers=headers))

            def post(path, token=None, host=None):
                headers = {"Content-Type": "application/json"}
                if token:
                    headers["X-Preview-Token"] = token
                if host:
                    headers["Host"] = host
                return urllib.request.urlopen(urllib.request.Request(base + path, data=b"{}", headers=headers))

            try:
                page = get("/").read().decode()
                self.assertIn(stand.preview.token, page)
                self.assertEqual(json.load(get("/api/map"))["folder"], stand.preview.rel)
                self.assertEqual(get("/picture").headers["Content-Type"], "image/png")
                saved = get("/download/json")
                self.assertEqual(saved.headers["Content-Disposition"], 'attachment; filename="features.map.json"')
                self.assertEqual(json.load(saved), json.loads((stand.path / "map.json").read_text(encoding="utf-8")))
                other = get("/download/geojson")
                self.assertEqual(other.headers["Content-Disposition"], 'attachment; filename="features.geojson"')
                self.assertEqual(json.load(other)["type"], "FeatureCollection")
                with self.assertRaises(urllib.error.HTTPError) as unknown:
                    get("/download/dwg")
                self.assertEqual(unknown.exception.code, 404)
                for call in (lambda: post("/api/undo"), lambda: post("/api/undo", token="wrong"),
                             lambda: post("/api/undo", token=stand.preview.token, host="evil.example"),
                             lambda: get("/api/map", Host="evil.example")):
                    with self.assertRaises(urllib.error.HTTPError) as refused:
                        call()
                    self.assertEqual(refused.exception.code, 403)
                for path in ("/../preview.py", "/style/../../README.md", "/%2e%2e/preview.py"):
                    with self.assertRaises(urllib.error.HTTPError) as missing:
                        get(path)
                    self.assertEqual(missing.exception.code, 404)
                self.assertEqual(json.load(post("/api/undo", token=stand.preview.token)), {"undone": False})
            finally:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
