"""Turns an Overpass answer (truck parkings, service and rest areas, truck
fuel stations) into the small GeoJSON file the Pauza Map tab reads.

Usage: python3 parkings.py overpass.json out.geojson
"""
import json
import sys

KEEP = ["name", "operator", "capacity:hgv", "capacity", "fee", "access", "hgv",
        "toilets", "shower", "opening_hours", "supervised", "surveillance",
        "brand", "amenity", "highway", "restaurant", "website"]


def kind(t):
    if t.get("amenity") == "fuel":
        return "fuel"
    if t.get("highway") == "services":
        return "services"
    if t.get("highway") == "rest_area":
        return "rest_area"
    return "parking"


def main(src, dst):
    data = json.load(open(src, encoding="utf-8"))
    feats = []
    seen = set()
    for el in data.get("elements", []):
        t = el.get("tags") or {}
        if el["type"] == "node":
            lon, lat = el.get("lon"), el.get("lat")
        else:
            c = el.get("center") or {}
            lon, lat = c.get("lon"), c.get("lat")
        if lon is None or lat is None:
            continue
        key = (el["type"], el["id"])
        if key in seen:
            continue
        seen.add(key)
        props = {k: t[k] for k in KEEP if k in t}
        props["kind"] = kind(t)
        props["osm"] = f"{el['type']}/{el['id']}"
        feats.append({"type": "Feature",
                      "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
                      "properties": props})
    out = {"type": "FeatureCollection",
           "attribution": "© OpenStreetMap contributors, ODbL 1.0 (openstreetmap.org/copyright)",
           "features": feats}
    json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"{len(feats)} places")
    if len(feats) < 100:
        sys.exit("too few places: the Overpass answer looks incomplete")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
