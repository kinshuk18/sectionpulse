"""Independent recount of "stretches that make up half of all added minutes", with no row limit.

.venv/bin/python -m scripts.check_half

Reads the full section_day Parquet and the full ranked-section table, aggregates in Arrow (not
through ml.officer_views), and prints the count, the margin around it and the row counts used,
so a cap or LIMIT upstream would show. Compares with reports/officer_views.json.
"""
import json

import numpy as np
import pyarrow.compute as pc
import pyarrow.parquet as pq

from etl.session import ROOT


def main():
    processed = ROOT / "data" / "processed"
    ranked = pq.read_table(processed / "ml" / "sections.parquet", columns=["from_code", "to_code", "artefact"])
    credible = ranked.filter(pc.is_null(ranked["artefact"])).select(["from_code", "to_code"])
    day = pq.read_table(processed / "section_day", columns=[
        "from_code", "to_code", "n_obs", "sum_delay_added", "n_into_last_stop", "sum_delay_added_into_last_stop"])
    day = day.append_column("s", pc.subtract(day["sum_delay_added"], day["sum_delay_added_into_last_stop"]))
    day = day.append_column("n", pc.subtract(day["n_obs"], day["n_into_last_stop"]))
    day = day.filter(pc.greater(day["n"], 0))
    per = day.group_by(["from_code", "to_code"]).aggregate([("s", "sum")])
    per = per.join(credible, ["from_code", "to_code"], join_type="inner")
    minutes = np.sort(np.asarray(per["s_sum"].to_numpy(zero_copy_only=False), dtype=np.int64))[::-1]
    minutes = minutes[minutes > 0]
    total = int(minutes.sum())
    cum = np.cumsum(minutes)
    needed = int(np.searchsorted(cum, total / 2) + 1)
    report = json.loads((ROOT / "reports" / "officer_views.json").read_text())["concentration"]
    print(f"section_day rows read: {day.num_rows:,}; ranked sections: {ranked.num_rows:,}; credible: {credible.num_rows:,}")
    print(f"credible sections adding delay: {len(minutes):,} (report: {report['sections_adding_delay']:,})")
    print(f"total minutes: {total:,} (report: {report['total_minutes']:,})")
    print(f"sections to reach half: {needed:,} (report: {report['sections_making_up_half']:,})")
    for k in (needed - 2, needed - 1, needed):
        print(f"  top {k:,}: {cum[k - 1] / total:.6f} of total; minutes of section {k:,}: {minutes[k - 1]:,}")
    ok = needed == report["sections_making_up_half"] and total == report["total_minutes"]
    print("MATCH" if ok else "MISMATCH")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
