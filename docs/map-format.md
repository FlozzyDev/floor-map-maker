# map.json

What `./map build` writes. In the office style the format is `shell-map/1.0`, the file the office booking app imports. Another style names its own format; the fields are the same.

Everything is map pixels; every position is a centre. Map pixel = image pixel x scale, rounded. No offset and no margin: the map's origin is the picture's top left corner. Ids are placeholders (`item-001`, `door-001`); an app makes its own on import.

| Field | Shape |
|---|---|
| `format` | The style's format string. |
| `sizes` | Template key -> `[width, height]` for every template used. An item is drawn at this size unless it has its own `size`. |
| `nodeSize` | `{single, multi}`: seat node diameters. |
| `wallThickness` | `{exterior, interior}` |
| `doorLengths` | `{small, medium, large}` |
| `iconSize` | `{item, room, large}` |
| `floorTextureKey` | Floor key. |
| `source` | `{image, image_size, scale}`: the picture's file name, its `[width, height]` in image pixels, and map pixels per image pixel (4 decimals). |
| `size` | `[width, height]` of the picture in map pixels. |
| `outline` | The exterior wall as points. |
| `foundation` | `{vertices: [{id, x, y}], edges: [{id, from, to, type}], strokeColor}`. Walls are split at junctions. An opening is a gap between two edges. |
| `doors` | `{id, x, y, wallType, size, length, double, wall}`. `wall` is an edge id. `length` is the drawn length (twice the preset for a double door). |
| `windows` | `{id, x1, y1, x2, y2, wallType}` |
| `sections` | Zones: `{id, type: "space-area", category, name, capacity, polygon, shellSpaceId}`, optional `labelAt`, `labelScale`. |
| `fillers` | `{id, type: "wall-filler", polygon}` |
| `stairs` | `{id, kind, up}` plus `x, y, width, height, start` (switchback, straight) or `centre, r: [inner, outer], angles` (curved, spiral). |
| `counters` | `{id, kind, x, y, width, height}` |
| `items` | Desks and furniture in draw order (the style's `draw_first` pieces, such as rugs, first): `{id, template, x, y, rotation, reservable}`, plus `labels` (`["D-014"]`), `flip`, `size` when set. `reservable` is `null`, `{"mode": "single"}` or `{"mode": "multi", "slots": n}`. |
| `icons` | `{id, template, name, x, y, rotation, width, height, tier}` |
| `missing` | Copied from the plan. |

Before writing the file the build makes the same checks the booking app makes on import: every item and icon names a template in the library, only reservable pieces are bookable, and every desk piece has a space type.

## Other formats

`./map export <name> geojson` writes `map.geojson`: one feature per floor outline, wall, door, window, zone, filler, item, seat and icon. Coordinates are map pixels with y pointing down, not longitude and latitude.
