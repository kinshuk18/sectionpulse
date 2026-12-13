"""Station code -> full name lookup for the UI (web/public/station-names.json).

Reads data/raw/station_full_names.csv (columns: station_name = code, station_full_name).
Only the code and the full name are written, in title case; zone and address are left out.
Used by both the full app and the public demo, so that every screen shows "Full Name (CODE)".

Run: python -m scripts.export_station_names
"""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "raw" / "station_full_names.csv"
TARGET = ROOT / "web" / "public" / "station-names.json"

def tidy(name: str) -> str:
    """ATARIA JN -> Ataria Jn"""
    return " ".join(w.capitalize() for w in name.strip().split())


def build(rows) -> dict[str, str]:
    names: dict[str, str] = {}
    for row in rows:
        code = (row.get("station_name") or "").strip().upper()
        full = (row.get("station_full_name") or "").strip()
        if code and full and code not in names:  # first entry wins on a repeated code
            names[code] = tidy(full)
    return names


def main() -> None:
    with SOURCE.open(newline="", encoding="utf-8") as f:
        names = build(csv.DictReader(f))
    TARGET.write_text(json.dumps(names, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print(f"{len(names)} station names -> {TARGET.relative_to(ROOT)} ({TARGET.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
