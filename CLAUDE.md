# Floor plan to map

This repo turns a picture of a floor plan into `map.json`, an interactive map built from a library of furniture art. You, the Claude Code session, do the tracing: look at the picture and write `plan.json` by hand, following this file and the style's rules. The code checks the plan, builds the map and draws it. Nothing here calls a model API, and none may be added.

Git Bash on Windows, or any bash on macOS and Linux. Run everything from the repo root.

## When someone asks for a map

1. Find the picture they mean. If they have not named one, ask for it.
2. `./map new <name> <picture>` makes `maps/<name>/` with a copy of the picture and a starter `plan.json`. The `null` values in it are yours to fill in. The style is written into the plan (`"style"`); it comes from `MAP_STYLE` or defaults to `office`.
3. Read the style's rules: `styles/<style>/RULES.md`. They say what the map is for and what the pieces mean.
4. Look at the whole picture first. For close-ups with pixel coordinates: `./map grid <name> <step> [x1 y1 x2 y2]` writes `maps/<name>/work/grid*.png` (lines every `step` image pixels, labelled; the optional box crops first). Read those images. A close-up is enlarged to 1800 px on its long side, but its labels are always image pixels, so read coordinates off the labels. A step of 50 over a quarter of the picture is a good start; use 10 or 20 on a small box to measure a wall or a door.
5. Count the work seats before placing anything. Put the number in `expected_seats` and how you counted in `count_note`. Count desk tops, not chairs: plans often draw extra chairs at the ends of a desk cluster. When the two disagree, say which you counted.
6. Measure the most common desk's width in image pixels: `desk_width`. Name the library piece it becomes: `desk_template`. This sets the scale of the whole map. Desks drawn edge to edge in a cluster cannot keep the style's gap at their drawn width: measure centre to centre instead and set `desk_width` a little under it, so the library desk leaves the gap. Keep the desks where the picture has them. The same goes for rows back to back: a desk piece's box includes its chair, and the gap is measured between boxes, so take the row spacing into account too. Pick the desk piece whose proportions fit both directions. Check both directions with the tightest spacing on the plan: scale is the piece's library width / `desk_width`, and spacing x scale must be at least the piece's size plus the style's gap. For example `desk/long` (88 x 56, gap 4) with rows 52 px apart needs a scale of 60 / 52 = 1.15 or more, so `desk_width` at most 88 / 1.15 = 76.
7. Trace in this order: exterior wall, interior walls, doors and openings, windows, rooms, counters, stairs, desks, furniture, icons, fillers, missing.
8. `./map build <name>`. Fix what it refuses. Read the warnings. A refusal names pieces as `item-NNN`: they are numbered from 1 in plan order, every desk of `desk_blocks` first, then `desks` (a cubicle row counts each seat), then `objects`.
9. `./map check <name>`, then look at `check.png` (a dot on every seat over the picture) and `compare.png` (picture next to map). Fix and rebuild until they agree.
10. Tell the person the map is ready: `maps/<name>/map.json`, with a short note of anything listed in `missing` and any guesses you made.

When a request comes from the preview page it names the map folder, and often an area in image pixels with the pieces inside it. Make that one change in `plan.json`, build, and say in a line or two what changed. Do not retrace the rest.

`examples/` holds finished maps: picture, `plan.json`, `map.json`, `map.png`. Read one before your first trace.

For a large plan, write `plan.json` with a short Python script in `maps/<name>/work/` when many pieces repeat (rows of desks, a run of windows). The plan file is what counts; the script is only a way to write it.

## Tracing rules

These hold for every style. A style's `RULES.md` adds its own.

### Walls, doors, windows
- A wall is a line down the middle of the wall. The exterior is one closed loop (first point repeated last); it is also the floor outline.
- A wall runs straight through doors and windows.
- A wall that ends on another wall is joined automatically. End it on the other wall's centre line.
- One thickness for exterior walls and one for interior walls per floor, measured on the picture.
- Trace from close-ups, one area at a time. Every room on the plan gets its own walls and doors, however small. Never merge several rooms into one box.
- A door is a stamp on a wall, no swing. Three lengths per floor (small, medium, large), measured on the picture. `double` draws two leaves.
- Do not chase door and window variants. Sliding, folding and bay forms are plain doors and windows.
- An `opening` is a break in a wall with no door: open doorways and elevator entrances.
- A window is two points along a wall. A glass partition between two rooms is a window on the interior wall.
- A niche or alcove that is open on one side gets walls on its closed sides only. If the picture is unclear, guess and say so in `missing`.
- Outdoor areas (car park, terrace) have no exterior wall of their own.

### Coordinates and size
- Everything in `plan.json` is image pixels, origin top left. No grid, no snapping.
- The plan is resized so the main desk comes out at its library size. Other pieces come out at their library size too, unless the plan gives a width.
- Furniture is never stretched on one axis: give a width, the height follows.
- Counters are the exception: free rectangles. Overlap two for an L. Run a wall counter a few pixels into the wall.

### Pieces
- Use library pieces as they are. Nothing is drawn per plan. `./map templates [space|object|icon]` lists them with their sizes; open a piece's SVG to see it.
- Every desk piece is one seat with one node. Mark work desks only: a chair at a table, in a lounge or beside a desk is furniture, not a seat. A desk with its own chair is a work desk wherever it stands, unless it is inside a zone that takes no furniture. `at` is the centre of the piece's box, chair included: for a desk piece that is a few pixels toward the seat from the middle of the drawn desk top.
- Desks never touch. The style sets the smallest gap; the build refuses less.
- Rotation is clockwise degrees. `flip` mirrors a piece left to right before rotating. At rotation 0 a piece faces the way its SVG is drawn (open the style's `catalog.html`): seating has its back at the top, so a couch against a west wall is 270.
- Icons name a place or a thing. Every icon has a name; it is drawn under the icon. An icon inside a zone whose name shares a word with the icon's name carries the zone's label instead, so do not add a second label.
- Stairs: a `stairs` entry with the up direction, plus a stairs icon. If the plan does not mark the direction, guess and say so in `missing`.

### Fillers and missing
- Look at `map.png` for labels sitting on furniture or doors: the build does not catch them. Move a zone label with `label_at`, or move the icon. Leave an icon's `size` to the build: to clear a label, move the icon rather than shrinking it.
- `map.png` is scaled to 1600 px on its long side. Read coordinates from the picture and its grid close-ups, never from `map.png`.
- Fillers come last. Cover what is solid on the plan: thick wall sections, the mass around elevator shafts, columns, closed shafts. They are wall-coloured and drawn over walls, zones and furniture, under doors, windows and icons.
- Anything on the plan with no library piece goes in `missing` with where it is. Do not substitute something unrelated.

## Reference

- `docs/plan-format.md`: every `plan.json` field.
- `docs/map-format.md`: every `map.json` field.
- `docs/styles.md`: how a style is made, and how to add an export format.

## Files

| Path | What it is |
|---|---|
| `map` | The commands. Run `./map` for the list. |
| `tools/build_map.py`, `tools/validate.py` | `plan.json` -> `map.json` and `background.png` (the picture at map size). |
| `tools/render_map.py` | `map.json` -> `map.html`. `./map build` screenshots it to `map.png` with a headless browser. |
| `tools/check_map.py` | `check.png`, `compare.png`. |
| `tools/export_map.py`, `tools/exports/` | Other file formats. |
| `tools/preview.py`, `tools/preview/` | `./map preview <name>`: the map in a browser with a chat. A request from that page starts a Claude Code session that may edit only that map's folder and run `./map build`, `grid`, `check` and `templates`. |
| `tools/build_index.py` | A style's `library/index.json` and `catalog.html`, from its SVG folders. |
| `tools/draw_pieces.py` | Draws the office style's own pieces (`styles/office/library/proposed`). |
| `styles/<style>/` | `style.json` (colours, sizes, rules, output format), `RULES.md`, `library/`. |
| `maps/` | Your maps. Not committed. |
| `tests/` | `python -m unittest discover tests` |

Keep docs and script output plain and short.
