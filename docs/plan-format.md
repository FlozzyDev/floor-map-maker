# plan.json

What the tracer writes. All coordinates are image pixels of the picture, origin top left. `./map build` turns it into `map.json`.

| Field | Meaning |
|---|---|
| `style` | The style folder in `styles/`. Written by `./map new`. Default `office`. |
| `image`, `image_size` | File name of the picture in the map folder, and its `[width, height]`. Written by `./map new`. The build refuses a size that is not the picture's. |
| `desk_width`, `desk_template` | Width in image pixels of the most common desk, and the library piece it becomes (the style's default when left out). Scale = that piece's library width / `desk_width`. For a cubicle floor measure one cell and use `cubicle/single` or `cubicle/wide`. |
| `scale` | Map pixels per image pixel, set directly. Only used when `desk_width` is not set (a floor with no desks). |
| `expected_seats`, `count_note` | Seats counted on the picture before placing anything, and how. The build stops if the placed seats differ. Every desk piece counts, and so does every object made bookable. |
| `wall_thickness` | `{"exterior": n, "interior": n}`. |
| `door_lengths` | `{"small": n, "medium": n, "large": n}`. |
| `walls` | `{"type": "exterior" or "interior", "points": [[x, y], ...]}`. One exterior wall, closed. |
| `doors` | `{"at": [x, y], "size": "medium", "double": false}`. Snaps to the nearest wall. `size` defaults to `medium`. A double door is two leaves of the size's length, so for a double door pick the size whose length is half the opening. |
| `openings` | `{"at": [x, y], "width": n}`. Cuts the nearest wall. |
| `windows` | `[[x1, y1], [x2, y2]]`. Both ends snap to the nearest wall. |
| `rooms` | `{"name", "category", "rect": [x1, y1, x2, y2]}`, or `"polygon": [[x, y], ...]` instead of `rect`. `category` is one of the style's zones (office style: `room`, `office`, `aoi`). Optional `label_at: [x, y]` and `label_scale` (default 0.8 when `label_at` is set). Optional `capacity`: the number of people a meeting room or office holds, counted from its chairs; left out, the style's default is used. An area of interest has none. |
| `sizes` | Optional `{"template key": width}` for a piece that should differ from its library size on the whole floor. |
| `desk_blocks` | A regular grid of desks: `{"template", "rotation", "xs": [...], "ys": [...]}`. One desk at every x, y pair. |
| `desks` | `{"template", "at": [x, y], "rotation", "flip", "width", "unreservable": [1], "note"}`. `at` is the centre. Only `template` and `at` are required. |
| `objects` | `{"template", "at", "rotation", "flip", "width"}`. To make one bookable add `"reservable": {"mode": "single"}` or `{"mode": "multi", "slots": n}` and a `"label"`; only pieces listed as reservable allow it. |
| `counters` | `{"rect": [x1, y1, x2, y2], "kind": "counter", "cabinet" or "panel"}`. Axis-aligned. |
| `stairs` | `{"kind": "switchback", "rect", "up": "n", "e", "s" or "w", "start": "left" or "right"}`; `{"kind": "straight", "rect", "up"}`; `{"kind": "curved", "centre", "r": [inner, outer], "angles": [a1, a2], "up": "cw" or "ccw"}`; `{"kind": "spiral", "centre", "r": outer, "up": "cw" or "ccw"}`. Angles are clockwise from east. |
| `fillers` | `{"rect": [x1, y1, x2, y2]}` or `{"polygon": [...]}`. |
| `icons` | `{"template": "icon/...", "name", "at", "size"}`. `size` is optional (`item`, `room`, `large`); the build picks it. |
| `floor` | Optional floor key from the style, such as `planks.oak`. |
| `missing` | `{"what", "at": [x, y]}`. |

A full plan using every field: `tests/fixtures/features/plan.json`. Real ones: `examples/*/plan.json`.
