# Floor Map Maker

Turn a picture of a floor plan into an interactive office map: walls, doors, rooms, desks, furniture and icons, drawn from a library of matching art. Claude Code does the tracing; this repo gives it the rules, the library and the tools to check its work.

![A floor plan and the map made from it](docs/images/fp_6.png)

It needs a Claude Code subscription and nothing else: no API key and nothing hosted. The tracing happens in your own Claude Code session, on your own machine.

Once a map exists, change it by pointing and asking: mark an area in the preview, say what should be different, and watch Claude Code do it. [More on the preview](#looking-at-a-map-and-changing-it).

![Marking four desks in the preview and asking for a round table in their place](docs/images/preview.gif)

## How it works

![The fp_6 map being built up: walls, doors and windows, rooms, counters, desks, furniture, icons](docs/images/build.gif)

1. You hand Claude Code a floor plan picture.
2. Claude looks at it, zooms into close-ups with a coordinate grid, counts the seats, and writes `plan.json`: every wall, door, room and desk, in the picture's pixels.
3. `./map build` checks the plan against the style's rules and library, scales it so the desks come out at their real size, and writes `map.json` plus a rendered `map.png`.
4. `./map check` puts a dot on every seat over the original picture and lays the map next to it. Claude compares the two, fixes what is off and builds again.

| 1. The picture | 2. A close-up from `./map grid` |
|---|---|
| ![The fp_6 floor plan picture](docs/images/stage-picture.png) | ![A close-up of the north-east corner with a labelled pixel grid](docs/images/stage-grid.png) |
| **3. The map from `./map build`** | **4. The seats from `./map check`** |
| ![The finished fp_6 map](docs/images/stage-map.png) | ![The picture with a red dot on every seat](docs/images/stage-check.png) |

The code is deterministic and never reads the picture. All judgement lives in `plan.json`, so a map can be corrected by hand, and two people can see exactly why it came out the way it did.

Out of the box the maps are in the style of the [office booking app](#the-office-style): same furniture art, same room rules, and a `map.json` that app imports as it is. Swap the style and the same process makes a different kind of map.

An earlier experiment, [floorplan-tracer](https://github.com/FlozzyDev/floorplan-tracer), tried the same job with an image model and computer vision. It gets walls only, and depends on a model that sometimes invents one; this project replaced it.

## Examples

A curved floor, an angled one and a larger one, from `examples/`:

![fp_2: a floor with curved outer walls](docs/images/fp_2.png)

![fp_4: a floor with angled outer walls](docs/images/fp_4.png)

![fp_5: a floor with 32 desks and a reception desk](docs/images/fp_5.png)

The examples were checked against their pictures and fixed. This one was not: a new picture, traced once by following `CLAUDE.md`. The only changes after the first build were the one the build refused (two desk rows too close) and one moved label. It has all 16 pod desks and every room, and it counts the small desk in the lounge as a seat. The narrow piece in the lounge has no library match and is listed in `missing`. It was traced before room capacity was counted from the chairs, so its conference room shows the default of 2.

![A new picture and its map from a single trace](docs/images/fresh-trace.png)

## Setup

Python 3.11 or later, and Edge, Chrome or Chromium for the rendered picture.

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt     # Windows (Git Bash)
.venv/bin/pip install -r requirements.txt         # macOS, Linux
./map                                             # lists the commands
```

## Making a map

Open Claude Code in this folder and ask:

> Make a map of ~/Downloads/third-floor.png

Claude follows `CLAUDE.md`: it starts the map, traces it, builds, checks, and tells you when `maps/third-floor/map.json` is ready, along with anything it could not place. A plan takes a few minutes. Ask for changes the same way ("the kitchen is missing a fridge", "those are standing desks").

The commands Claude uses, which you can run too:

```bash
./map new <name> <picture>          # start maps/<name>
./map grid <name> <step> [box]      # close-up with a coordinate grid
./map build <name>                  # plan.json -> map.json, map.html, map.png
./map check <name>                  # check.png and compare.png
./map export <name> geojson         # another file format
./map preview <name> [port]         # the map in a browser, with a chat for changes
./map templates [space|object|icon] # the library
```

## Looking at a map and changing it

```bash
./map preview third-floor
```

opens the map at http://127.0.0.1:8765 beside a chat. Drag a box over part of the map (or click one piece), say what should change, and Claude Code edits `plan.json` and rebuilds the map while you watch.

- **The marked area goes with the request.** Claude is told the area in the picture's pixels, which pieces have their centre in it, and how to get a close-up of just that corner, so it does not have to read the whole plan again to find "these desks". The request in the recording at the top took 17 seconds; the wait is shortened in it.
- **It is the same Claude Code.** The page starts the `claude` command in this folder, so it uses your subscription and the rules in `CLAUDE.md`. The chat keeps one session going, so "a bit further left" works as a follow-up.
- **It uses Sonnet** unless told otherwise: these are small edits to one file, and a smaller model is quicker and lighter on a subscription. On the two requests tried on each model (move a desk; swap four desks for a table), Sonnet took 9 and 19 seconds, Haiku 12 and 38, and the largest model 16 and 22; all three built first time. To change it, put `PREVIEW_MODEL=haiku` (or `opus`, or `default` for whatever your Claude Code uses) in `local.env`.
- **Undo** puts `plan.json` back to what it was before the last change, one step per change.
- **Nothing to save.** Each change is written to the map folder as it happens. The download buttons under the map hand you `map.json`, or any export format such as GeoJSON, as it stands at that moment.
- **Map / Picture** fades the map out over the original picture, to check a change against the plan.
- **Not on the map** lists what the plan recorded as left out or guessed. Clicking an entry marks that spot.

The preview is a viewer with a chat, not an editor: nothing is dragged into place by hand.

What the page can make Claude Code do is narrow. It listens on this machine only, a change needs a token that only the page it served holds, and the session it starts may read the repo, edit files in that one map folder, and run `./map build`, `grid`, `check` and `templates`. Any other command or file is refused. Without Claude Code installed the map still shows and the chat is off.

## The office style

`styles/office/` is the default. Its 162 pieces (desks, cubicles, parking spaces, 115 furniture objects, 29 icons) are the art of the office booking app, and its rules match how that app thinks about a floor: meeting rooms and offices are bookable zones with no furniture in them, desks are single seats, couches and tables can be made bookable with one or several slots. A floor's Map tab in that app takes the `map.json` as it is.

`examples/` has eight floors made this way. They are the same eight demo floors the app ships with.

## Other styles

Everything that makes a map look and behave a certain way lives in `styles/<name>/`: the art, colours, room kinds, sizes, seat names and the output format. Copy the office style, swap the SVGs and edit `style.json`, and the same tracing process makes maps for another kind of space or another app. `docs/styles.md` walks through it, and `tests/fixtures/styles/mini/` is a complete three-piece style.

For apps that want a different file, `./map export` writes other formats from the same map. GeoJSON is built in; a new format is one Python file.

## Tests

```bash
.venv/Scripts/python -m unittest discover tests     # Windows (Git Bash)
.venv/bin/python -m unittest discover tests         # macOS, Linux
```

The eight examples rebuild exactly to their committed maps, and one test plan using every feature (cubicle rows and packs, all four stair kinds, openings, fillers, counters, bookable furniture, every icon tier) builds and renders to a fixed output. Other tests cover every refusal, the style switch, the export, the library index and the commands. The preview's tests run its request and undo logic and its server against a stand-in for Claude Code, so they never start it.

## Layout

```
map              the commands
CLAUDE.md        how Claude traces a plan
tools/           build, render, check, export, preview, library tools (Python)
styles/office/   the default style: style.json, RULES.md, library/
examples/        eight finished maps
docs/            plan and map formats, making a style
tests/
```

## Limits

- A map is a best guess. Expect to fix a few things: an odd piece of furniture, a door on the wrong side of a corner. Anything Claude could not place is listed in `missing`.
- The same picture can come out slightly differently on two runs.
- Clean, top-down plans work best. A photo of a printed plan, or a plan with heavy hatching, takes longer and needs more fixing.
- Counters cannot be rotated, doors have no swing, and furniture follows the library: nothing is drawn per plan.
- A change asked for in the preview is Claude's reading of one sentence. Look at the result; Undo is one click.

## Licence

MIT, including the art. See [LICENSE](LICENSE). The preview page's three typefaces are under the SIL Open Font License; see `tools/preview/fonts/OFL.txt`.
