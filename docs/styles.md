# Styles

A style is everything that makes a map look and behave a certain way: the furniture art, the colours, the room kinds, the sizes, and the file format that comes out. The code has none of these built in. `styles/office/` is the default; it makes maps for the office booking app.

A plan picks its style with `"style"`. `./map new` writes the one in `MAP_STYLE` (set it in `local.env` or the shell), else `office`.

## Making one

1. Copy `styles/office/` to `styles/<name>/`.
2. Replace the art in `library/`. Folder layout:
   - `library/desks/<family>/<variant>_<family>_template.svg`: bookable pieces. Mark the seat with `<circle id="portrait" cx=".." cy=".." .../>`; the node is drawn there.
   - `library/objects/<category>/<family>/<variant>.svg`: furniture. An `NN-` prefix on the file name sets its order.
   - `library/icons/<category>/icon<Name>.svg`.
   - `library/reservable-families.json`: `{"families": [...]}`, the object families that may be made bookable.
   - SVG `width` and `height` are the piece's size in map pixels.
3. `./map library <name>` writes `library/index.json` and `catalog.html`. Open the catalog to check the art.
4. Edit `style.json` (below) and `RULES.md`: what the map is for, and the rules a tracer should keep.
5. `MAP_STYLE=<name> ./map new <map> <picture>`, then trace as usual.

`tests/fixtures/styles/mini/` is a complete style with three pieces, used by the tests.

## style.json

| Key | What it sets |
|---|---|
| `format` | The `format` string written into `map.json`. |
| `library` | Path of the index, from the style folder. |
| `desk_template` | The desk a plan's `desk_width` refers to when it does not say. |
| `floor`, `floors` | The default floor key, and the floor colours. `floors` has up to three kinds, each drawn with its own pattern: `planks` (four colours: three tones and the seam), `carpetTiles` (two tones and the seam), `porcelain` (three tones and the grout). |
| `walls` | `default` thickness when a plan gives none, `limits` for the warning, `color`. |
| `doors` | `default` lengths, `limits`, `color`, and `gap_color` (the line between double doors). |
| `windows` | `outer` and `inner` line colours. |
| `nodes` | `single` and `multi` diameters, `fill`, `stroke`. |
| `seat_label` | Seat names, numbered in order: `D-{n:03d}` gives `D-001`. |
| `desks` | `min_gap` between desk pieces; `may_touch`, key prefixes that may sit edge to edge, overlapping by up to `touch_overlap` unless the piece is in `touch_overlap_exempt`. |
| `blocks` | Optional row and pack names (`cubicle/pack-08`) placed as single pieces: the `family`, each `kinds` name and the piece it repeats, and the `pinwheel` piece. |
| `draw_first` | Key prefixes drawn under everything else, such as rugs. |
| `zones` | The room kinds a plan may use. Each has a `label`, a default `capacity` (or `null`), a `color`, and `holds_furniture`. |
| `zone_color` | Colour for a zone kind with none of its own. |
| `icons` | `sizes` for the three tiers, `item_icons` (drawn small unless they name their zone), and `large_zone`: the short side, in map pixels, above which a zone's own icon is drawn large. |
| `text` | Label `font`, `color`, and the `halo` drawn behind it. |
| `background`, `stairs`, `counters` | Colours. `counters` is fill and outline per counter kind. |
| `index` | For `./map library`: `space_types`, `icon_categories` and `family_names` (names for folders and families; anything not listed is titled from its folder name), `first` (keys listed first), `unthemed` (objects drawn without theme classes). |

## A new export format

Add `tools/exports/<format>.py` with an `EXTENSION` and `export(shell, library, style)` returning the file's text. `./map export <map> <format>` then writes `map.<EXTENSION>` beside `map.json`. `tools/exports/geojson.py` is the example.
