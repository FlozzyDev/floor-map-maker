# Office style

Maps for desk and room booking. A map built in this style imports into the office booking app as it is: a floor's Map tab (floor settings) takes `map.json`. Every piece here is the same art the app draws.

## Rooms
- Meeting rooms and offices are zones only: a coloured area with a name. No desk, table or chair is placed inside; the build refuses it.
- Telling them apart: a room with one desk and its chair is an office; a room with a table and chairs on two or more sides is a meeting room. When a plan could be either, say which you chose in `missing`.
- Areas of interest (`aoi`: lobby, break room, lounge, kitchen, server room) are zones that may hold furniture. Lobbies and break rooms are open areas: place their chairs, tables, couches and plants.
- Capacity: count the chairs at a meeting room's table and give the room that `capacity`. Left out, the build uses 1 for an office and 2 for a meeting room. An area of interest has none. Admins can change it in the app.
- Restrooms: each is its own room with its own walls and an icon. No zone, no fixtures.
- Server rooms are areas of interest: a zone with the server room icon. Racks are `cabinet` counters; the library has no rack piece, so list them in `missing` too.
- Other specialty rooms (storage, janitor, electrical) get an icon and stay empty. If one holds a desk, place the desk only.
- Elevators: each shaft gets its own walls, an opening instead of a door, and an icon.

## Desks
- A `desk/*` piece has its seat at the top edge at rotation 0.
- At least 4 px between two desk pieces (map pixels), aim for 4 to 8. Cubicles may touch each other; so may `desk/wing`.
- A reception desk is a bookable desk: one seat, counted in `expected_seats`. No desk shapes built by hand: an L-shaped or reception desk is a single desk at a larger width, or `desk/crescent` for a curved one. Keep it close to the size of the other desks.
- A cubicle is a desk. The library holds single cubicles. A row or pack name is placed as single cubicles side by side, sharing their dividers: `cubicle/row-NN`, `pack-NN`, `wideRow-NN`, `widePack-NN`, `deepRow-NN`, `straightRow-NN`, `straightPack-NN` (NN is the seat count, two digits; a pack is two rows back to back) and `cubicle/pinwheel` (four), with `at` at the centre of the whole block. Rows run 2 to 12 seats, packs 4 to 24.
- `unreservable: [1]` keeps a desk on the map but not bookable.

## Furniture
- `counterTable/stools-*` has its stools along the bottom edge at rotation 0. Use it for a kitchen island or bar with stools.

## Bookable furniture
- Only pieces listed as `reservable` by `./map templates object` may be made bookable: `"reservable": {"mode": "single"}`, or `{"mode": "multi", "slots": n}` (2 to 50) for a piece several people book at once, plus a `"label"`.
- Icons and labels are never bookable.

## Sizes
All map pixels. The same on every map.

- Seat node: 37 (single), 48 (multi), whatever the piece under it.
- Icons: library art is 48 x 48, drawn at 40 (`item`), 64 (`room`) or 96 (`large`). Item tier by default for printer, water fountain, package pickup, AED, fire extinguisher, first aid, EV charging, trash, lockers, accessible. Everything else is room tier. An icon that names the zone it sits in is room tier, and large when that zone is at least 640 px on its short side. A plan can force a tier with `size`.
- Desks: `desk/standard` 64 x 56, `desk/wide` 80 x 56, `desk/standing` 80 x 56, `desk/long` 88 x 56, `desk/solid` 48 x 54, `desk/deep` 48 x 80, `desk/corner` 80 x 80, `desk/cornerLong` 104 x 104, `desk/wing` 96 x 64, `desk/oval` 96 x 64, `desk/crescent` 112 x 112, `desk/arc` 176 x 64.
- Cubicles: `cubicle/single` 72 x 72, `cubicle/wide` 92 x 72, `cubicle/straight` 72 x 60, `cubicle/deep` 72 x 108.
- `spot/standard` 32 x 32, `parkingSpace/standard` 64 x 128.
- Walls and doors come from the plan. The app accepts wall thickness 4 to 64 and door length 20 to 400; the build warns outside that.

## Floors
`porcelain.cream` unless the plan sets `floor`. Others: `planks.oak`, `planks.walnut`, `planks.ash`, `planks.honey`, `carpetTiles.sage`, `carpetTiles.warmGray`, `carpetTiles.slateBlue`, `carpetTiles.sand`, `porcelain.greige`, `porcelain.lightGray`, `porcelain.slate`.

## Library
162 pieces: 18 space pieces (12 desks, 4 cubicles, 1 spot, 1 parking space), 115 objects in 42 families, 29 icons. `catalog.html` in this folder shows them all. The pieces under `library/proposed/` are drawn by `tools/draw_pieces.py`.
