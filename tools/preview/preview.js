"use strict";

const token = document.querySelector('meta[name="preview-token"]').content;
const $ = (id) => document.getElementById(id);
const stage = $("stage");
const canvas = $("canvas");
const marks = $("marks");
const log = $("log");

let map = null;
let view = { x: 0, y: 0, k: 1 };
let box = null; // marked area, map pixels [x1, y1, x2, y2]
let mode = "select";
let busy = false;
let fitted = false;

const post = (path, body) =>
	fetch(path, {
		method: "POST",
		headers: { "Content-Type": "application/json", "X-Preview-Token": token },
		body: JSON.stringify(body || {}),
	});

function say(kind, text) {
	const line = document.createElement("p");
	line.className = kind;
	line.textContent = text;
	log.append(line);
	log.scrollTop = log.scrollHeight;
	return line;
}

function plural(n, word) {
	return `${n} ${word}${n === 1 ? "" : "s"}`;
}

// ---- the map

function place() {
	canvas.style.transform = `translate(${view.x}px, ${view.y}px) scale(${view.k})`;
}

function fit() {
	const [w, h] = map.size;
	const pad = 24;
	const k = Math.min((stage.clientWidth - pad * 2) / w, (stage.clientHeight - pad * 2) / h);
	view = { k, x: (stage.clientWidth - w * k) / 2, y: (stage.clientHeight - h * k) / 2 };
	place();
}

function toMap(event) {
	const r = stage.getBoundingClientRect();
	return [(event.clientX - r.left - view.x) / view.k, (event.clientY - r.top - view.y) / view.k];
}

function inRing(x, y, ring) {
	let hit = false;
	for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
		const [x1, y1] = ring[i];
		const [x2, y2] = ring[j];
		if (y1 > y !== y2 > y && x < x1 + ((y - y1) * (x2 - x1)) / (y2 - y1)) hit = !hit;
	}
	return hit;
}

function inBox(b) {
	const [x1, y1, x2, y2] = [Math.min(b[0], b[2]), Math.min(b[1], b[3]), Math.max(b[0], b[2]), Math.max(b[1], b[3])];
	return map.pieces.filter((p) => p.at[0] >= x1 && p.at[0] <= x2 && p.at[1] >= y1 && p.at[1] <= y2);
}

// a click marks the piece under it: the smallest one, so a desk wins over the room it stands in
function pieceAt(x, y) {
	const span = (p) => {
		const xs = p.outline.map((q) => q[0]);
		const ys = p.outline.map((q) => q[1]);
		return (Math.max(...xs) - Math.min(...xs)) * (Math.max(...ys) - Math.min(...ys));
	};
	return map.pieces.filter((p) => inRing(x, y, p.outline)).sort((a, b) => span(a) - span(b))[0];
}

function describe(found) {
	const order = [
		["seat", "desk"],
		["item", "piece of furniture"],
		["section", "room"],
		["icon", "icon"],
		["door", "door"],
		["window", "window"],
		["counter", "counter"],
	];
	const counts = {};
	for (const p of found) {
		const key = p.kind === "item" && p.seat ? "seat" : p.kind;
		counts[key] = (counts[key] || 0) + 1;
	}
	const parts = order
		.filter(([key]) => counts[key])
		.map(([key, word]) => (key === "item" ? `${counts[key]} furniture` : plural(counts[key], word)));
	return parts.length ? parts.join(", ") : "nothing inside";
}

function areaText() {
	const k = map.scale;
	const [x1, y1, x2, y2] = box.map((v) => Math.round(v / k));
	return `${describe(inBox(box))} · ${Math.min(x1, x2)},${Math.min(y1, y2)} to ${Math.max(x1, x2)},${Math.max(y1, y2)}`;
}

function drawMarks(live) {
	const b = live || box;
	marks.replaceChildren();
	if (!b) {
		$("marked").hidden = true;
		return;
	}
	const ns = "http://www.w3.org/2000/svg";
	const rect = document.createElementNS(ns, "rect");
	rect.setAttribute("class", "area");
	rect.setAttribute("x", Math.min(b[0], b[2]));
	rect.setAttribute("y", Math.min(b[1], b[3]));
	rect.setAttribute("width", Math.abs(b[2] - b[0]));
	rect.setAttribute("height", Math.abs(b[3] - b[1]));
	marks.append(rect);
	for (const p of inBox(b)) {
		const shape = document.createElementNS(ns, "polygon");
		shape.setAttribute("class", "piece");
		shape.setAttribute("points", p.outline.map((q) => q.join(",")).join(" "));
		marks.append(shape);
	}
	if (!live) {
		$("marked").hidden = false;
		$("marked-text").textContent = areaText();
	}
}

function setBox(next) {
	box = next;
	drawMarks();
}

function setMode(next) {
	mode = next;
	$("mode-select").setAttribute("aria-pressed", String(mode === "select"));
	$("mode-move").setAttribute("aria-pressed", String(mode === "move"));
	stage.classList.toggle("moving", mode === "move");
}

let drag = null;

stage.addEventListener("pointerdown", (event) => {
	if (!map) return;
	stage.setPointerCapture(event.pointerId);
	const moving = mode === "move" || event.button === 1 || event.button === 2 || event.shiftKey;
	drag = { moving, sx: event.clientX, sy: event.clientY, vx: view.x, vy: view.y, start: toMap(event) };
});

stage.addEventListener("pointermove", (event) => {
	if (!drag) return;
	if (drag.moving) {
		view.x = drag.vx + event.clientX - drag.sx;
		view.y = drag.vy + event.clientY - drag.sy;
		place();
	} else {
		drawMarks([...drag.start, ...toMap(event)]);
	}
});

stage.addEventListener("pointerup", (event) => {
	if (!drag) return;
	const moved = Math.hypot(event.clientX - drag.sx, event.clientY - drag.sy);
	if (!drag.moving) {
		if (moved < 5) {
			const hit = pieceAt(...drag.start);
			if (hit) {
				const xs = hit.outline.map((q) => q[0]);
				const ys = hit.outline.map((q) => q[1]);
				setBox([Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]);
			} else {
				setBox(null);
			}
		} else {
			setBox([...drag.start, ...toMap(event)]);
		}
	}
	drag = null;
});

stage.addEventListener("contextmenu", (event) => event.preventDefault());

stage.addEventListener(
	"wheel",
	(event) => {
		if (!map) return;
		event.preventDefault();
		const r = stage.getBoundingClientRect();
		const px = event.clientX - r.left;
		const py = event.clientY - r.top;
		const k = Math.min(8, Math.max(0.1, view.k * Math.exp(-event.deltaY * 0.0015)));
		view.x = px - ((px - view.x) / view.k) * k;
		view.y = py - ((py - view.y) / view.k) * k;
		view.k = k;
		place();
	},
	{ passive: false },
);

stage.addEventListener("keydown", (event) => {
	const step = { ArrowLeft: [40, 0], ArrowRight: [-40, 0], ArrowUp: [0, 40], ArrowDown: [0, -40] }[event.key];
	if (step) {
		view.x += step[0];
		view.y += step[1];
	} else if (event.key === "+" || event.key === "=") view.k *= 1.2;
	else if (event.key === "-") view.k /= 1.2;
	else if (event.key === "Escape") setBox(null);
	else return;
	event.preventDefault();
	place();
});

function show(next) {
	map = next;
	const [w, h] = map.size;
	document.title = `${map.name} · map preview`;
	$("name").textContent = map.name.split("/").pop().replace(/[_-]+/g, " ");
	$("seats").textContent = map.seats;
	const c = map.counts;
	const counts = [
		["desks", c.desks],
		["rooms", c.rooms],
		["furniture", c.furniture],
		["doors", c.doors],
		["windows", c.windows],
	];
	$("counts").replaceChildren(
		...counts.map(([word, n]) => {
			const row = document.createElement("div");
			const dt = document.createElement("dt");
			const dd = document.createElement("dd");
			dt.textContent = word;
			dd.textContent = n;
			row.append(dt, dd);
			return row;
		}),
	);
	$("hint").textContent =
		`Drag to mark an area, or click one piece. Scroll to zoom. Built from ${map.picture}; ` +
		`positions in ${map.folder}/plan.json are pixels of that picture.`;
	// no taller than the map needs at this width, so a narrow screen is not left with an empty band
	stage.style.maxHeight = `${Math.round((stage.clientWidth * h) / w + 48)}px`;
	canvas.style.width = `${w}px`;
	canvas.style.height = `${h}px`;
	$("picture").src = `/picture?${Date.now()}`;
	$("drawing").innerHTML = map.svg;
	marks.setAttribute("viewBox", `0 0 ${w} ${h}`);
	$("undo").disabled = busy || map.undo === 0;
	$("undo").textContent = map.undo ? `Undo (${map.undo})` : "Undo";
	const list = $("missing");
	list.replaceChildren(
		...map.missing.map((m) => {
			const row = document.createElement("li");
			const where = document.createElement("button");
			where.type = "button";
			where.textContent = `${m.at[0]},${m.at[1]}`;
			where.title = "Mark this spot";
			where.addEventListener("click", () => {
				const [x, y] = [m.at[0] * map.scale, m.at[1] * map.scale];
				setBox([x - 60, y - 60, x + 60, y + 60]);
				stage.scrollIntoView({ block: "nearest" });
			});
			const what = document.createElement("span");
			what.textContent = m.what;
			row.append(where, what);
			return row;
		}),
	);
	$("saved").textContent = `Changes are saved in ${map.folder} as you go. Download:`;
	$("downloads").replaceChildren(
		...map.formats.map((kind) => {
			const link = document.createElement("a");
			link.className = "chip";
			link.href = `/download/${kind}`;
			link.download = "";
			link.textContent = kind === "json" ? "map.json" : kind;
			return link;
		}),
	);
	$("missing-block").hidden = map.missing.length === 0;
	if (!fitted) {
		fit();
		fitted = true;
	}
	drawMarks();
}

async function load() {
	const response = await fetch("/api/map");
	show(await response.json());
}

$("mode-select").addEventListener("click", () => setMode("select"));
$("mode-move").addEventListener("click", () => setMode("move"));
$("fit").addEventListener("click", fit);
$("clear").addEventListener("click", () => setBox(null));
$("blend").addEventListener("input", (event) => {
	$("drawing").style.opacity = event.target.value / 100;
});
window.addEventListener("resize", () => map && fit());

// ---- the chat

function setBusy(next) {
	busy = next;
	$("text").disabled = busy || !map.claude;
	$("send").hidden = busy;
	$("send").disabled = !map.claude;
	$("stop").hidden = !busy;
	$("undo").disabled = busy || map.undo === 0;
	$("session").textContent = `${map.model} · ${busy ? "working" : "idle"}`;
}

async function ask(text) {
	say("you", text);
	if (box) say("area", areaText());
	const waiting = say("sys busy", "");
	setBusy(true);
	let changed = false;
	try {
		const response = await post("/api/ask", { text, box });
		if (!response.ok) {
			say("error", (await response.json()).error);
			return;
		}
		const reader = response.body.getReader();
		const decoder = new TextDecoder();
		let rest = "";
		for (;;) {
			const { done, value } = await reader.read();
			if (done) break;
			rest += decoder.decode(value, { stream: true });
			const lines = rest.split("\n");
			rest = lines.pop();
			for (const raw of lines) {
				if (!raw.trim()) continue;
				const line = JSON.parse(raw);
				if (line.kind === "map") await load();
				else if (line.kind === "done") changed = line.changed;
				else {
					say(line.kind, line.text);
					log.append(waiting);
				}
			}
		}
	} catch (error) {
		say("error", `The preview server did not answer (${error.message}).`);
	} finally {
		waiting.remove();
		await load();
		setBusy(false);
		if (!changed) say("sys", "plan.json was not changed.");
		$("text").focus();
	}
}

$("ask").addEventListener("submit", (event) => {
	event.preventDefault();
	const text = $("text").value.trim();
	if (!text || busy) return;
	$("text").value = "";
	ask(text);
});

$("text").addEventListener("keydown", (event) => {
	if (event.key === "Enter" && !event.shiftKey) {
		event.preventDefault();
		$("ask").requestSubmit();
	}
});

$("stop").addEventListener("click", () => post("/api/stop"));

$("undo").addEventListener("click", async () => {
	const response = await post("/api/undo");
	if ((await response.json()).undone) say("sys", "undone: plan.json is back to before the last change.");
	await load();
});

load().then(() => {
	setBusy(map.busy);
	say("sys", `map folder ${map.folder}`);
	if (map.claude) {
		say("sys", "Mark an area on the map, then say what to change. Claude Code edits plan.json and rebuilds the map.");
	} else {
		say("error", "The claude command was not found, so the chat is off. Install Claude Code and start the preview again.");
	}
});
