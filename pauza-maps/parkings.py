"""Turns OpenStreetMap places exported by osmium (GeoJSON sequence of truck
parkings, service and rest areas and fuel stations) into the small GeoJSON
file the Pauza Map tab reads. Only places for trucks are kept.

Usage: python3 parkings.py places.geojsonseq out.geojson
"""
import json
import sys

KEEP = ["name", "operator", "capacity:hgv", "capacity", "fee", "access", "hgv",
        "toilets", "shower", "opening_hours", "supervised", "surveillance",
        "brand", "amenity", "highway", "restaurant", "website"]
TRUCKS = ("yes", "designated")


def kind(t):
    if t.get("highway") == "services":
        return "services"
    if t.get("highway") == "rest_area":
        return "rest_area"
    # Only fuel stations mapped as open to trucks or selling truck diesel.
    if t.get("amenity") == "fuel" and (t.get("hgv") in TRUCKS or t.get("fuel:HGV_diesel") == "yes"):
        return "fuel"
    if t.get("amenity") == "parking" and (t.get("hgv") in TRUCKS or t.get("parking") == "truck" or "capacity:hgv" in t):
        return "parking"
    return None


def centre(g):
    """A point for the place: the point itself, or the middle of its outline."""
    if g["type"] == "Point":
        return g["coordinates"]
    pts = []
    def walk(c):
        if isinstance(c[0], (int, float)):
            pts.append(c)
        else:
            for x in c:
                walk(x)
    walk(g["coordinates"])
    if not pts:
        return None
    return [sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)]


def main(src, dst):
    feats, counts = [], {}
    with open(src, encoding="utf-8") as f:
        for line in f:
            line = line.strip().lstrip("\x1e")
            if not line:
                continue
            el = json.loads(line)
            t = el.get("properties") or {}
            k = kind(t)
            if not k or t.get("access") in ("private", "no"):
                continue
            c = centre(el["geometry"])
            if not c:
                continue
            props = {x: t[x] for x in KEEP if x in t}
            props["kind"] = k
            if "@type" in t and "@id" in t:
                props["osm"] = f"{t['@type']}/{t['@id']}"
            counts[k] = counts.get(k, 0) + 1
            feats.append({"type": "Feature",
                          "geometry": {"type": "Point", "coordinates": [round(c[0], 6), round(c[1], 6)]},
                          "properties": props})
    out = {"type": "FeatureCollection",
           "attribution": "© OpenStreetMap contributors, ODbL 1.0 (openstreetmap.org/copyright)",
           "features": feats}
    json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(len(feats), "places", counts)
    if len(feats) < 100:
        sys.exit("too few places: the export looks incomplete")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
