"""Builds the destination search list of the Pauza Map tab from OpenStreetMap
places exported by osmium (GeoJSON sequence): towns and villages, industrial
estates, companies and warehouses, ports, truck stops and named streets.

Each line of the output (gzip, tab separated) is:
    name, kind, longitude, latitude, town
where town is the nearest town or village (for streets and companies), so
"Calle Mayor" can be told apart in every town that has one. Streets are kept
once per name and town.

Usage: python3 search_index.py search.geojsonseq out.tsv.gz
"""
import gzip
import json
import math
import sys

PLACE_KINDS = {"city", "town", "village", "hamlet", "suburb", "quarter", "neighbourhood", "locality", "isolated_dwelling"}
# Towns a street or company is named after: the nearest of these.
TOWN_KINDS = {"city", "town", "village", "hamlet", "suburb", "quarter"}


def kind_of(t, geom):
    p = t.get("place")
    if p in PLACE_KINDS and geom == "Point":
        return {"quarter": "suburb", "neighbourhood": "suburb", "isolated_dwelling": "hamlet"}.get(p, p)
    if t.get("aeroway") == "aerodrome":
        return "airport"
    if t.get("landuse") == "port" or t.get("industrial") == "port":
        return "port"
    if t.get("highway") in ("services", "rest_area"):
        return t["highway"]
    if t.get("amenity") == "fuel":
        return "fuel"
    if t.get("amenity") == "parking":
        return "parking" if t.get("hgv") in ("yes", "designated") or t.get("parking") == "truck" else None
    if t.get("amenity") == "marketplace":
        return "company"
    if t.get("landuse") in ("industrial", "logistics") and geom != "LineString":
        return "industrial"
    if t.get("industrial") or t.get("man_made") == "works" or t.get("building") in ("warehouse", "industrial") \
            or t.get("office") in ("company", "logistics") or t.get("shop") == "wholesale":
        return "company"
    if t.get("highway") and geom == "LineString":
        return "street"
    return None


def centre(g):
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
    if g["type"] == "LineString":
        return pts[len(pts) // 2]
    return [sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)]


def clean(s):
    return " ".join(str(s).replace("\t", " ").split())


def main(src, dst):
    items = []
    with open(src, encoding="utf-8") as f:
        for line in f:
            line = line.strip().lstrip("\x1e")
            if not line:
                continue
            el = json.loads(line)
            t = el.get("properties") or {}
            name = clean(t.get("name") or t.get("brand") or "")
            if not name:
                continue
            k = kind_of(t, el["geometry"]["type"])
            if not k:
                continue
            c = centre(el["geometry"])
            items.append((name, k, round(c[0], 5), round(c[1], 5)))

    # Nearest town for each item, through a grid of about 11 km cells.
    cell = 0.1
    grid = {}
    for name, k, lon, lat in items:
        if k in TOWN_KINDS:
            grid.setdefault((int(lon // cell), int(lat // cell)), []).append((name, lon, lat, k))

    def town(lon, lat):
        best, bd = "", 1e9
        cx, cy = int(lon // cell), int(lat // cell)
        coslat = math.cos(math.radians(lat))
        for r in range(0, 4):
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    if max(abs(dx), abs(dy)) != r:
                        continue
                    for n, x, y, k in grid.get((cx + dx, cy + dy), ()):
                        # Real towns count a little more than suburbs and hamlets.
                        w = 0.6 if k in ("city", "town") else 1.0
                        d = (((x - lon) * coslat) ** 2 + (y - lat) ** 2) * w
                        if d < bd:
                            best, bd = n, d
            if best and r >= 1:
                break
        return best

    seen = set()
    rows = 0
    counts = {}
    with gzip.open(dst, "wt", encoding="utf-8", compresslevel=9) as out:
        for name, k, lon, lat in items:
            near = "" if k in ("city", "town") else town(lon, lat)
            if near == name:
                near = ""
            key = (name.lower(), k, near.lower()) if k in ("street", "company", "fuel", "industrial") else None
            if key:
                if key in seen:
                    continue
                seen.add(key)
            out.write(f"{name}\t{k}\t{lon}\t{lat}\t{near}\n")
            rows += 1
            counts[k] = counts.get(k, 0) + 1
    print(rows, "names", dict(sorted(counts.items(), key=lambda x: -x[1])))
    if rows < 10000:
        sys.exit("too few names: the export looks incomplete")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
