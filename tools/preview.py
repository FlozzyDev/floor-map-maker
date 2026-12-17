"""A local page that shows a map and passes change requests to Claude Code.

Nothing here calls a model: the page's chat starts the `claude` command in this repo, the same
program a person runs in a terminal, limited to the map's own folder and the ./map commands.
"""
import contextlib
import io
import json
import math
import mimetypes
import os
import secrets
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from build_map import build
from common import ROOT, load_style, map_folder, read_plan
from export_map import FORMATS, export
from render_map import render

PAGE = Path(__file__).resolve().parent / "preview"
KINDS = {"item": "items", "icon": "icons", "section": "sections", "door": "doors", "window": "windows", "counter": "counters"}
OUTPUT_LINES = 8
COMMAND_WIDTH = 120
# Changes from the page are small edits to one file. "default" leaves the choice to Claude Code's own setting.
DEFAULT_MODEL = "sonnet"
# How Claude Code words a command it was not allowed to run; the page shows one plain line for these.
REFUSED = ("requires approval", "require approval", "can't be checked before it runs", "was not granted", "permission")


def turned_box(x, y, w, h, rotation=0):
    a = math.radians(rotation)
    return [[round(x + dx * math.cos(a) - dy * math.sin(a), 1), round(y + dx * math.sin(a) + dy * math.cos(a), 1)]
            for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]


def centre(ring):
    return [round(sum(p[0] for p in ring) / len(ring), 1), round(sum(p[1] for p in ring) / len(ring), 1)]


def pieces(m):
    """Everything on a map that can be pointed at: id, kind, a label, its centre and its outline, in map pixels."""
    out = []
    for item in m["items"]:
        w, h = item.get("size") or m["sizes"][item["template"]]
        label = item["template"] + (" " + " ".join(item["labels"]) if item.get("labels") else "")
        out.append({"id": item["id"], "kind": "item", "label": label, "seat": bool(item["reservable"]),
                    "at": [item["x"], item["y"]], "rotation": item.get("rotation", 0),
                    "outline": turned_box(item["x"], item["y"], w, h, item.get("rotation", 0))})
    for icon in m["icons"]:
        out.append({"id": icon["id"], "kind": "icon", "label": f'{icon["template"]} "{icon["name"]}"', "at": [icon["x"], icon["y"]],
                    "outline": turned_box(icon["x"], icon["y"], icon["width"], icon["height"])})
    for sec in m["sections"]:
        out.append({"id": sec["id"], "kind": "section", "label": f'{sec["category"]} "{sec["name"]}"',
                    "at": centre(sec["polygon"]), "outline": sec["polygon"]})
    for door in m["doors"]:
        label = f'door {door["size"]}' + (" double" if door.get("double") else "")
        out.append({"id": door["id"], "kind": "door", "label": label, "at": [door["x"], door["y"]],
                    "outline": turned_box(door["x"], door["y"], door["length"], door["length"])})
    for win in m["windows"]:
        x, y = (win["x1"] + win["x2"]) / 2, (win["y1"] + win["y2"]) / 2
        length = math.hypot(win["x2"] - win["x1"], win["y2"] - win["y1"])
        turn = math.degrees(math.atan2(win["y2"] - win["y1"], win["x2"] - win["x1"]))
        out.append({"id": win["id"], "kind": "window", "label": "window", "at": [round(x, 1), round(y, 1)],
                    "outline": turned_box(x, y, length, 16, turn)})
    for c in m.get("counters", []):
        out.append({"id": c["id"], "kind": "counter", "label": c.get("kind", "counter"), "at": [c["x"], c["y"]],
                    "outline": turned_box(c["x"], c["y"], c["width"], c["height"])})
    return out


def in_box(found, box):
    """The pieces whose centre lies in a box [x1, y1, x2, y2], map pixels."""
    x1, y1, x2, y2 = min(box[0], box[2]), min(box[1], box[3]), max(box[0], box[2]), max(box[1], box[3])
    return [p for p in found if x1 <= p["at"][0] <= x2 and y1 <= p["at"][1] <= y2]


def seat_count(m, library):
    total = 0
    for item in m["items"]:
        if item["reservable"]:
            total += len(library[item["template"]].get("nodeAnchors", [[0, 0]])) - len(item.get("unreservable", []))
    return total


def request_text(name, rel, text, box, m, undone=False, first=True):
    """What Claude Code is told for one message from the page. Positions are turned back into image pixels, which is what plan.json holds."""
    k = m["source"]["scale"]
    px = lambda v: round(v / k)
    lines = []
    if first:
        lines += [f"You are changing a finished map from its preview page. The map folder is {rel}.",
                  f"Edit only {rel}/plan.json, with the Edit tool, then run ./map build {name} and fix what it refuses.",
                  "You can run ./map build, grid, check and templates, each on its own; no other command will run.",
                  "Make the change asked for and nothing else: do not retrace the rest of the plan.",
                  "CLAUDE.md has the tracing rules and the style's RULES.md the piece rules; read what the change needs.",
                  "If the number of seats changes, change expected_seats to match and say so.",
                  "Finish with one or two short plain lines saying what changed. No markdown.", ""]
    if undone:
        lines += ["The person pressed Undo: plan.json is back to what it was before your last change.", ""]
    lines.append(f"Request: {text.strip()}")
    if box:
        x1, y1, x2, y2 = px(min(box[0], box[2])), px(min(box[1], box[3])), px(max(box[0], box[2])), px(max(box[1], box[3]))
        lines += ["", f"The person marked an area on the map. In image pixels it is x {x1} to {x2}, y {y1} to {y2}.",
                  f"A close-up of it with coordinates: ./map grid {name} 20 {x1} {y1} {x2} {y2}"]
        inside = in_box(pieces(m), box)
        if inside:
            lines.append("Pieces with their centre in the area (image pixels):")
            lines += [f'  {p["id"]} {p["label"]} at {px(p["at"][0])},{px(p["at"][1])}'
                      + (f' rotation {p["rotation"]}' if p.get("rotation") else "") for p in inside]
        else:
            lines.append("No piece has its centre in the area.")
    return "\n".join(lines)


def allowed_tools(rel):
    return ["Read", "Glob", "Grep", f"Edit({rel}/**)",
            "Bash(./map build:*)", "Bash(./map grid:*)", "Bash(./map check:*)", "Bash(./map templates:*)"]


def short(path):
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return Path(path).name


def lines_from(event):
    """One line of Claude Code's stream as the short lines the page shows."""
    kind = event.get("type")
    if kind == "assistant":
        for block in event["message"]["content"]:
            if block.get("type") == "text" and block["text"].strip():
                yield {"kind": "say", "text": block["text"].strip()}
            elif block.get("type") == "tool_use":
                tool, given = block["name"], block.get("input", {})
                if tool == "Bash":
                    first, *more = given.get("command", "").strip().splitlines() or [""]
                    yield {"kind": "run", "text": first[:COMMAND_WIDTH] + (" ..." if more or len(first) > COMMAND_WIDTH else "")}
                elif tool in ("Read", "Edit", "Write"):
                    yield {"kind": "do", "text": f'{tool.lower()} {short(given.get("file_path", ""))}'}
                else:
                    yield {"kind": "do", "text": f'{tool.lower()} {given.get("pattern", "")}'.strip()}
    elif kind == "user":
        for block in event["message"]["content"]:
            if isinstance(block, dict) and block.get("type") == "tool_result" and block.get("is_error"):
                content = block.get("content")
                text = content if isinstance(content, str) else " ".join(c.get("text", "") for c in content or [] if isinstance(c, dict))
                shown = [line for line in text.splitlines() if line.strip()][:OUTPUT_LINES]
                if any(mark in text for mark in REFUSED):
                    shown = ["not run: the preview only lets Claude Code run ./map commands"]
                if shown:
                    yield {"kind": "out", "text": "\n".join(shown)}
    elif kind == "result" and event.get("is_error"):
        yield {"kind": "error", "text": str(event.get("result") or "Claude Code stopped with an error.")}


class Preview:
    """One map folder, its undo history and the Claude Code session that changes it."""

    def __init__(self, name, claude=None):
        self.name = name
        self.folder = map_folder(name)
        self.rel = self.folder.resolve().relative_to(ROOT).as_posix()
        self.plan = self.folder / "plan.json"
        self.undo_dir = self.folder / "work" / "undo"
        self.claude = claude if claude is not None else shutil.which("claude")
        self.model = os.environ.get("PREVIEW_MODEL", "").strip() or DEFAULT_MODEL
        self.token = secrets.token_urlsafe(24)
        self.lock = threading.Lock()
        self.process = None
        self.session = None
        self.undone = False

    def snapshots(self):
        return sorted(self.undo_dir.glob("*.json")) if self.undo_dir.is_dir() else []

    def rebuild(self):
        """Build and draw the map. Returns the build's refusal, or None."""
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                build(self.folder)
                render(self.folder)
        except SystemExit as stop:
            return str(stop)
        except (KeyError, ValueError, TypeError) as error:
            return f"plan.json could not be built: {error!r}"
        return None

    def state(self):
        if not (self.folder / "map.json").exists():
            self.rebuild()
        m = json.loads((self.folder / "map.json").read_text(encoding="utf-8"))
        style = load_style(read_plan(self.folder))
        with contextlib.redirect_stdout(io.StringIO()):
            page = render(self.folder, style)
        up = os.path.relpath(style.dir, self.folder).replace(os.sep, "/")
        svg = page[page.index("<svg"):].replace(f'href="{up}/', 'href="/style/')
        library = style.library()
        kinds = [library[i["template"]]["kind"] for i in m["items"]]
        return {"name": self.name, "folder": self.rel, "picture": m["source"]["image"], "size": m["size"], "scale": m["source"]["scale"],
                "svg": svg, "pieces": pieces(m), "seats": seat_count(m, library),
                "counts": {"desks": kinds.count("space"), "furniture": len(kinds) - kinds.count("space"), "rooms": len(m["sections"]),
                           "doors": len(m["doors"]), "windows": len(m["windows"])},
                "missing": m.get("missing", []), "undo": len(self.snapshots()), "busy": self.process is not None,
                "claude": bool(self.claude), "model": self.model, "formats": ["json", *FORMATS]}

    def download(self, kind):
        """The map as it stands, as (file name, bytes): map.json, or one of the export formats."""
        name = self.folder.name
        if kind == "json":
            return f"{name}.map.json", (self.folder / "map.json").read_bytes()
        if kind not in FORMATS:
            return None
        with contextlib.redirect_stdout(io.StringIO()):
            out = export(self.folder, kind)
        return f"{name}{out.suffix}", out.read_bytes()

    def undo(self):
        saved = self.snapshots()
        if not saved or self.process:
            return False
        self.plan.write_bytes(saved[-1].read_bytes())
        saved[-1].unlink()
        self.undone = True
        self.rebuild()
        return True

    def stop(self):
        if self.process:
            self.process.terminate()

    def ask(self, text, box):
        """Run one request through Claude Code. Yields the lines for the page, the last one kind "done"."""
        if not self.claude:
            yield {"kind": "error", "text": "The claude command was not found. Install Claude Code, sign in, and start the preview again."}
            yield {"kind": "done", "changed": False}
            return
        if not self.lock.acquire(blocking=False):
            yield {"kind": "error", "text": "Claude Code is still working on the last request."}
            yield {"kind": "done", "changed": False}
            return
        try:
            m = json.loads((self.folder / "map.json").read_text(encoding="utf-8"))
            before = self.plan.read_bytes()
            self.undo_dir.mkdir(parents=True, exist_ok=True)
            saved = self.snapshots()
            snapshot = self.undo_dir / f"{int(saved[-1].stem) + 1 if saved else 1:04d}.json"
            snapshot.write_bytes(before)
            command = [self.claude, "-p", "--output-format", "stream-json", "--verbose", "--allowedTools", *allowed_tools(self.rel)]
            if self.model != "default":
                command += ["--model", self.model]
            if self.session:
                command += ["--resume", self.session]
            prompt = request_text(self.name, self.rel, text, box, m, undone=self.undone, first=not self.session)
            self.undone = False
            self.process = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                            encoding="utf-8", errors="replace")
            self.process.stdin.write(prompt)
            self.process.stdin.close()
            seen = (self.folder / "map.json").stat().st_mtime
            for raw in self.process.stdout:
                try:
                    event = json.loads(raw)
                except ValueError:
                    continue
                if event.get("type") == "system" and event.get("subtype") == "init":
                    self.session = event.get("session_id")
                yield from lines_from(event)
                now = (self.folder / "map.json").stat().st_mtime
                if now != seen:
                    seen = now
                    yield {"kind": "map"}
            code = self.process.wait()
            self.process.stdout.close()
            self.process = None
            changed = self.plan.read_bytes() != before
            if not changed:
                snapshot.unlink()
            elif (refusal := self.rebuild()):
                yield {"kind": "error", "text": f"The plan was changed but does not build:\n{refusal}\nPress Undo to go back, or ask for a fix."}
            if code and not changed:
                yield {"kind": "error", "text": "Claude Code stopped before changing anything."}
            yield {"kind": "done", "changed": changed}
        finally:
            self.process = None
            self.lock.release()


def handler(preview, port):
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, body, kind="application/json", status=200):
            data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def file(self, path, base):
            path = (base / path).resolve()
            if base.resolve() not in path.parents or not path.is_file():
                return self.send({"error": "not found"}, status=404)
            self.send(path.read_bytes(), mimetypes.guess_type(path.name)[0] or "application/octet-stream")

        def local(self):
            """Only this machine's own page may talk to the server: the address must be local, and a change needs the page's token."""
            if self.headers.get("Host") not in hosts:
                self.send({"error": "not this preview"}, status=403)
                return False
            return True

        def do_GET(self):
            if not self.local():
                return
            path = self.path.split("?")[0]
            if path == "/":
                page = (PAGE / "index.html").read_text(encoding="utf-8").replace("{{token}}", preview.token)
                self.send(page.encode("utf-8"), "text/html; charset=utf-8")
            elif path == "/api/map":
                self.send(preview.state())
            elif path.startswith("/download/"):
                found = preview.download(path[len("/download/"):])
                if not found:
                    return self.send({"error": "not found"}, status=404)
                name, data = found
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Disposition", f'attachment; filename="{name}"')
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
            elif path == "/picture":
                self.file(read_plan(preview.folder)["image"], preview.folder)
            elif path.startswith("/style/"):
                self.file(path[len("/style/"):], load_style(read_plan(preview.folder)).dir)
            else:
                self.file(path.lstrip("/"), PAGE)

        def do_POST(self):
            if not self.local():
                return
            if self.headers.get("X-Preview-Token") != preview.token:
                return self.send({"error": "not this preview"}, status=403)
            length = int(self.headers.get("Content-Length") or 0)
            given = json.loads(self.rfile.read(length) or b"{}") if length else {}
            if self.path == "/api/undo":
                self.send({"undone": preview.undo()})
            elif self.path == "/api/stop":
                preview.stop()
                self.send({"stopped": True})
            elif self.path == "/api/ask":
                text, box = str(given.get("text", "")).strip(), given.get("box")
                if not text or len(text) > 4000:
                    return self.send({"error": "say what to change, in under 4000 characters"}, status=400)
                if box is not None and not (isinstance(box, list) and len(box) == 4 and all(isinstance(v, (int, float)) for v in box)):
                    return self.send({"error": "bad area"}, status=400)
                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                try:
                    for line in preview.ask(text, box):
                        self.wfile.write((json.dumps(line) + "\n").encode("utf-8"))
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionError):
                    preview.stop()
            else:
                self.send({"error": "not found"}, status=404)

    return Handler


def main():
    name = sys.argv[1]
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8765
    preview = Preview(name)
    refusal = preview.rebuild()
    if refusal:
        raise SystemExit(refusal)
    server = ThreadingHTTPServer(("127.0.0.1", port), handler(preview, port))
    print(f"preview of {preview.rel}: http://127.0.0.1:{port}  (Ctrl+C to stop)", flush=True)
    if not preview.claude:
        print("the claude command was not found: the map shows, the chat is off", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        preview.stop()


if __name__ == "__main__":
    main()
