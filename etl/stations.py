"""Station coordinates: match by code, else by unique normalised name in the same zone."""
import re


def normalise(name: str) -> str:
    words = re.sub(r"[^A-Z0-9]+", " ", (name or "").upper()).split()
    while words and words[-1] in {"JN", "JUNCTION"}:
        words.pop()
    return "".join(words)


def match_stations(codes, full_names, features):
    """codes: iterable of station codes. full_names: {code: (name, zone)}.
    features: GeoJSON features of stations.json. Coordinates are only copied, never estimated."""
    by_code, by_name = {}, {}
    for f in features:
        geom, p = f.get("geometry"), f["properties"]
        if not geom or not geom.get("coordinates"):
            continue
        lon, lat = geom["coordinates"][:2]
        by_code[p["code"]] = (lat, lon)
        key = (normalise(p.get("name")), p.get("zone"))
        by_name.setdefault(key, set()).add((lat, lon))

    out = []
    for code in sorted(codes):
        name, zone = full_names.get(code, (None, None))
        coords, source = by_code.get(code), "code"
        if coords is None:
            hits = by_name.get((normalise(name), zone), set()) if normalise(name) and zone else set()
            coords, source = (next(iter(hits)), "name") if len(hits) == 1 else (None, "none")
        lat, lon = coords if coords else (None, None)
        out.append((code, name, zone, lat, lon, source))
    return out
