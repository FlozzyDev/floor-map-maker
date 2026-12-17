"""map.json as GeoJSON: one feature per wall, door, window, zone, item, seat and icon.

Coordinates are map pixels with y pointing down, not longitude and latitude. Tools that take plain
planar GeoJSON (QGIS, shapely, a CAD import) read it as drawn; a web map needs its own projection.
"""
import json

from common import seat_points

EXTENSION = "geojson"


def feature(kind, geometry, **properties):
    return {"type": "Feature", "geometry": geometry, "properties": {"kind": kind, **properties}}


def ring(points):
    points = [list(p) for p in points]
    return points if points[0] == points[-1] else points + [points[0]]


def export(shell, library, style):
    pos = {v["id"]: [v["x"], v["y"]] for v in shell["foundation"]["vertices"]}
    out = [feature("floor", {"type": "Polygon", "coordinates": [ring(shell["outline"])]}, style=style.name)]
    for e in shell["foundation"]["edges"]:
        out.append(feature("wall", {"type": "LineString", "coordinates": [pos[e["from"]], pos[e["to"]]]},
                           id=e["id"], wall=e["type"], thickness=shell["wallThickness"][e["type"]]))
    for d in shell["doors"]:
        out.append(feature("door", {"type": "Point", "coordinates": [d["x"], d["y"]]},
                           id=d["id"], wall=d["wall"], size=d["size"], length=d["length"], double=d["double"]))
    for w in shell["windows"]:
        out.append(feature("window", {"type": "LineString", "coordinates": [[w["x1"], w["y1"]], [w["x2"], w["y2"]]]}, id=w["id"]))
    for sec in shell["sections"]:
        out.append(feature("zone", {"type": "Polygon", "coordinates": [ring(sec["polygon"])]},
                           id=sec["id"], name=sec["name"], category=sec["category"], capacity=sec["capacity"]))
    for f in shell["fillers"]:
        out.append(feature("filler", {"type": "Polygon", "coordinates": [ring(f["polygon"])]}, id=f["id"]))
    for item in shell["items"]:
        t = library[item["template"]]
        width, height = item.get("size") or shell["sizes"][item["template"]]
        out.append(feature("item", {"type": "Point", "coordinates": [item["x"], item["y"]]},
                           id=item["id"], template=item["template"], name=t["name"], rotation=item["rotation"],
                           width=width, height=height, flip=bool(item.get("flip")), reservable=item["reservable"]))
        if item["reservable"]:
            labels = item.get("labels") or [t["name"]]
            for n, (x, y) in enumerate(seat_points(item, t, shell["sizes"])):
                out.append(feature("seat", {"type": "Point", "coordinates": [round(x, 1), round(y, 1)]},
                                   item=item["id"], label=labels[n] if n < len(labels) else None, mode=item["reservable"]["mode"],
                                   slots=item["reservable"].get("slots", 1)))
    for i in shell["icons"]:
        out.append(feature("icon", {"type": "Point", "coordinates": [i["x"], i["y"]]},
                           id=i["id"], template=i["template"], name=i["name"], tier=i["tier"]))
    collection = {"type": "FeatureCollection", "properties": {"format": shell["format"], "size": shell["size"], "units": "map pixels"},
                  "features": out}
    return json.dumps(collection, indent=1) + "\n"
