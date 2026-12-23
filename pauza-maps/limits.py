"""Turns OpenStreetMap roads, bridges and barriers with truck limits, exported
by osmium as a GeoJSON sequence, into the small GeoJSON file of truck limit
signs that the Pauza Map tab reads.

Each feature is one point where a sign stands:
- a limit on a road or bridge (maxheight, maxweight, maxaxleload, maxlength,
  maxwidth) is placed in the middle of that road piece;
- a road closed to trucks (hgv=no) is marked where it starts and ends, where
  a driver would turn into it;
- a limit on a node (a barrier, a low gate) is placed on it.

Properties: h height (m), w weight (t), ax axle load (t), l length (m),
wd width (m), no 1 when trucks may not enter, osm the source way or node.

Usage: python3 limits.py roads.geojsonseq out.geojson
"""
import json
import re
import sys

# Roads a truck could try; footways, paths and tracks are left out.
ROADS = {"motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link",
         "secondary", "secondary_link", "tertiary", "tertiary_link", "unclassified",
         "residential", "living_street", "service", "road"}

NUM = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*([a-zA-Z']*)\s*$")
FEET = re.compile(r"^\s*(\d+)\s*'\s*(?:(\d+)\s*\"?)?\s*$")


def metres(v, top=10):
    """3.8, "3.8 m", "3,8", 12'6" -> metres; None when it is not a number."""
    if not v:
        return None
    v = v.split(";")[0]
    m = FEET.match(v)
    if m:
        return round(int(m.group(1)) * 0.3048 + int(m.group(2) or 0) * 0.0254, 2)
    m = NUM.match(v)
    if not m or m.group(2) not in ("", "m"):
        return None
    x = float(m.group(1).replace(",", "."))
    return x if 0.5 <= x <= top else None


def tonnes(v):
    """12, "12 t", "7,5", "3500 kg" -> tonnes; None when it is not a number."""
    if not v:
        return None
    v = v.split(";")[0]
    m = NUM.match(v)
    if not m:
        return None
    x = float(m.group(1).replace(",", "."))
    unit = m.group(2).lower()
    if unit == "kg":
        x /= 1000
    elif unit not in ("", "t"):
        return None
    return round(x, 1) if 0.5 <= x <= 100 else None


def limits(t):
    out = {}
    h = metres(t.get("maxheight:physical")) or metres(t.get("maxheight"))
    # Below 2.5 m it is a garage or car park entrance, not a road a truck
    # would try: left out, it would only crowd the towns.
    if h and h >= 2.5:
        out["h"] = h
    w = tonnes(t.get("maxweight:hgv")) or tonnes(t.get("maxweight"))
    if w:
        out["w"] = w
    ax = tonnes(t.get("maxaxleload"))
    if ax:
        out["ax"] = ax
    ln = metres(t.get("maxlength:hgv"), 30) or metres(t.get("maxlength"), 30)
    if ln and ln >= 3:
        out["l"] = ln
    wd = metres(t.get("maxwidth:physical")) or metres(t.get("maxwidth"))
    # Below 2 m it is a bollard or a gate on a footpath.
    if wd and wd >= 2:
        out["wd"] = wd
    return out


def walk(g):
    """The points of a line (or of the first line of a multi-line)."""
    if g["type"] == "Point":
        return [g["coordinates"]]
    if g["type"] == "LineString":
        return g["coordinates"]
    if g["type"] == "MultiLineString" and g["coordinates"]:
        return g["coordinates"][0]
    return []


def rnd(c):
    return [round(c[0], 6), round(c[1], 6)]


def main(src, dst):
    feats, seen, counts = [], set(), {}

    def add(c, props):
        key = (round(c[0], 5), round(c[1], 5), tuple(sorted(props.items())))
        if key in seen:
            return
        seen.add(key)
        for k in props:
            if k != "osm":
                counts[k] = counts.get(k, 0) + 1
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": rnd(c)}, "properties": props})

    with open(src, encoding="utf-8") as f:
        for line in f:
            line = line.strip().lstrip("\x1e")
            if not line:
                continue
            el = json.loads(line)
            t = el.get("properties") or {}
            pts = walk(el["geometry"])
            if not pts:
                continue
            node = el["geometry"]["type"] == "Point"
            if not node and t.get("highway") not in ROADS:
                continue
            # Car park lanes and private drives are not truck roads.
            if t.get("service") in ("parking_aisle", "driveway", "drive-through"):
                continue
            osm = f"{t.get('@type', '')}/{t.get('@id', '')}"
            lim = limits(t)
            if lim:
                lim["osm"] = osm
                add(pts[len(pts) // 2], lim)
            if not node and t.get("hgv") == "no" and t.get("access") not in ("no", "private"):
                add(pts[0], {"no": 1, "osm": osm})
                if len(pts) > 1:
                    add(pts[-1], {"no": 1, "osm": osm})

    out = {"type": "FeatureCollection",
           "attribution": "© OpenStreetMap contributors, ODbL 1.0 (openstreetmap.org/copyright)",
           "features": feats}
    json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(len(feats), "signs", counts)
    if len(feats) < 100:
        sys.exit("too few truck limits: the export looks incomplete")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
