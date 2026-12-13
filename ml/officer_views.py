"""Plain summaries over credible sections only: concentration, zones, months and section cards.

.venv/bin/python -m ml.officer_views        (needs the ETL and ml.bottlenecks outputs)

Writes reports/officer_views.json and reports/section_cards.json.

credible  = ranked by ml.bottlenecks (30 days of data or more) and not flagged as suspect there.
minutes   = minutes of delay added on a section, summed over every train run, minus minutes made up.
            Hops into a run's last stop are left out, as in the ranking.
These describe patterns in scraped data. They say nothing about causes.
"""
import calendar
import json

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from etl.session import ROOT

TOP_N = 10                  # sections in the monthly view
ZONE_TOP = 5                # sections listed under each zone
CARD_MIN_DAYS, CARD_MIN_RUNS = 90, 100   # below either, no section card
NO_ZONE = (None, "", "?")


def section_totals(section_day: pa.Table) -> dict:
    """{(from, to): {month: (train runs, minutes added)}}, hops into the last stop left out."""
    t = pa.table({
        "from_code": section_day["from_code"], "to_code": section_day["to_code"],
        "month": pc.strftime(section_day["date"], format="%Y-%m"),
        "n": pc.subtract(section_day["n_obs"], section_day["n_into_last_stop"]),
        "s": pc.subtract(section_day["sum_delay_added"], section_day["sum_delay_added_into_last_stop"]),
    })
    g = t.group_by(["from_code", "to_code", "month"]).aggregate([("n", "sum"), ("s", "sum")])
    out: dict = {}
    for f, to, m, n, s in zip(*[g[c].to_pylist() for c in ("from_code", "to_code", "month", "n_sum", "s_sum")]):
        if n > 0:
            out.setdefault((f, to), {})[m] = (n, s)
    return out


def minutes_and_runs(months: dict) -> tuple:
    return sum(s for _, s in months.values()), sum(n for n, _ in months.values())


def by_minutes(credible: list, totals: dict) -> list:
    """Credible sections that add delay on balance, most minutes first."""
    adding = [k for k in credible if minutes_and_runs(totals[k])[0] > 0]
    return sorted(adding, key=lambda k: (-minutes_and_runs(totals[k])[0], k))


def concentration(ordered: list, totals: dict) -> dict:
    minutes = [minutes_and_runs(totals[k])[0] for k in ordered]
    total = sum(minutes)
    out = {"sections_adding_delay": len(ordered), "total_minutes": int(total),
           "total_train_runs": sum(minutes_and_runs(totals[k])[1] for k in ordered)}
    for n in (10, 20):
        out[f"top_{n}"] = {"share": round(sum(minutes[:n]) / total, 4) if total else 0.0,
                           "minutes": int(sum(minutes[:n])),
                           "train_runs": sum(minutes_and_runs(totals[k])[1] for k in ordered[:n])}
    running, needed = 0, 0
    while needed < len(minutes) and running < total / 2:
        running += minutes[needed]
        needed += 1
    out["sections_making_up_half"] = needed
    return out


def solid_zones(features: list, other_zone: dict) -> dict:
    """{station code: zone} where stations.json has the exact code with a zone, and the second
    station file does not name a different one."""
    out = {}
    for f in features:
        code, zone = f["properties"].get("code"), f["properties"].get("zone")
        if zone in NO_ZONE:
            continue
        other = other_zone.get(code)
        if other in NO_ZONE or other.upper() == zone.upper():
            out[code] = zone.upper()
    return out


def share_of_minutes(part: list, whole: list, totals: dict) -> float:
    """Added minutes of `part` over those of `whole`, counting only sections that add on balance."""
    added = lambda keys: sum(minutes_and_runs(totals[k])[0] for k in by_minutes(keys, totals))
    total = added(whole)
    return round(added(part) / total, 4) if total else 0.0


def zone_view(credible: list, totals: dict, zone_of: dict, describe) -> dict:
    """Rank zones, and sections inside each zone, by minutes added. A section is placed only if
    both its ends have a solid zone and it is the same one."""
    stations = sorted({c for k in credible for c in k})
    matched = sum(c in zone_of for c in stations)
    placed: dict = {}
    unmatched = crossing = 0
    for k in credible:
        a, b = zone_of.get(k[0]), zone_of.get(k[1])
        if a is None or b is None:
            unmatched += 1
        elif a != b:
            crossing += 1
        else:
            placed.setdefault(a, []).append(k)
    zones = []
    for zone, keys in placed.items():
        ordered = by_minutes(keys, totals)
        minutes = sum(minutes_and_runs(totals[k])[0] for k in ordered)
        runs = sum(minutes_and_runs(totals[k])[1] for k in ordered)
        zones.append({"zone": zone, "sections": len(keys), "sections_adding_delay": len(ordered),
                      "minutes": int(minutes), "train_runs": runs,
                      "minutes_per_train_run": round(minutes / runs, 2) if runs else 0.0,
                      "top_sections": [describe(k) for k in ordered[:ZONE_TOP]]})
    zones.sort(key=lambda z: (-z["minutes"], z["zone"]))
    included = sum(len(v) for v in placed.values())
    return {"stations": len(stations), "stations_matched": matched,
            "station_match_rate": round(matched / len(stations), 4) if stations else 0.0,
            "credible_sections": len(credible), "sections_included": included,
            "sections_left_out": len(credible) - included,
            "sections_included_share": round(included / len(credible), 4) if credible else 0.0,
            "minutes_included_share": share_of_minutes([k for v in placed.values() for k in v], credible, totals),
            "top_20_sections_included": sum(k in {p for v in placed.values() for p in v}
                                            for k in by_minutes(credible, totals)[:20]),
            "left_out_station_not_matched": unmatched, "left_out_crosses_two_zones": crossing,
            "zones": zones}


def month_label(month: str) -> str:
    year, m = month.split("-")
    return f"{calendar.month_name[int(m)]} {year}"


def month_view(keys: list, totals: dict, describe) -> dict:
    months = sorted({m for k in keys for m in totals[k]})
    mean = lambda n, s: round(s / n, 2)
    overall = []
    for m in months:
        n = sum(totals[k].get(m, (0, 0))[0] for k in keys)
        s = sum(totals[k].get(m, (0, 0))[1] for k in keys)
        overall.append({"month": m, "label": month_label(m), "train_runs": n, "minutes_per_train_run": mean(n, s)})
    rank = sorted(overall, key=lambda r: (-r["minutes_per_train_run"], r["month"]))
    worst, best = rank[:3], rank[-1]
    listed = ", ".join(f"{r['label']} ({r['minutes_per_train_run']:.1f} min)" for r in worst)
    statement = (f"Across these {len(keys)} sections, trains lost the most time on average in {listed}; "
                 f"the least in {best['label']} ({best['minutes_per_train_run']:.1f} min). "
                 f"{month_label(months[0])} and {month_label(months[-1])} are part months.")
    return {"label": "Pattern, not cause.", "statement": statement, "overall": overall,
            "sections": [describe(k) | {"months": [
                {"month": m, "train_runs": totals[k][m][0], "minutes_per_train_run": mean(*totals[k][m])}
                for m in months if m in totals[k]]} for k in keys]}


def cards(credible: list, stats: dict, totals: dict, trains: dict) -> dict:
    """One row per credible section with a large enough sample."""
    out = {}
    for k in credible:
        days, share = stats[k]
        minutes, runs = minutes_and_runs(totals[k])
        if days >= CARD_MIN_DAYS and runs >= CARD_MIN_RUNS:
            out[f"{k[0]}|{k[1]}"] = [days, runs, trains[k], round(minutes / runs, 2), round(share, 4)]
    return out


def distinct_trains(folder) -> dict:
    """{(from, to): different train numbers}, read a month at a time to keep memory low."""
    keys = ["from_code", "to_code", "train_no"]
    parts = [pq.read_table(month, columns=keys + ["into_last_stop"], filters=[("into_last_stop", "=", False)])
             .group_by(keys).aggregate([]) for month in sorted(folder.glob("month=*"))]
    pairs = pa.concat_tables(parts).group_by(keys).aggregate([])
    g = pairs.group_by(["from_code", "to_code"]).aggregate([("train_no", "count")])
    return {(f, t): n for f, t, n in zip(*[g[c].to_pylist() for c in ("from_code", "to_code", "train_no_count")])}


def main():
    processed, raw, reports = ROOT / "data" / "processed", ROOT / "data" / "raw", ROOT / "reports"
    ranked = pq.read_table(processed / "ml" / "sections.parquet",
                           columns=["from_code", "to_code", "n_days", "persistence", "artefact"])
    ok = ranked.filter(pc.is_null(ranked["artefact"]))
    stats = {(f, t): (d, p) for f, t, d, p in
             zip(*[ok[c].to_pylist() for c in ("from_code", "to_code", "n_days", "persistence")])}
    credible = sorted(stats)
    totals = section_totals(pq.read_table(processed / "section_day", columns=[
        "date", "from_code", "to_code", "n_obs", "sum_delay_added", "n_into_last_stop",
        "sum_delay_added_into_last_stop"]))
    trains = distinct_trains(processed / "sections")
    names = {r["station_code"]: (r["station_name"], r["zone"])
             for r in pq.read_table(processed / "stations").to_pylist()}
    features = json.loads((raw / "stations.json").read_text())["features"]
    zone_of = solid_zones(features, {c: z for c, (_, z) in names.items()})

    def describe(k):
        minutes, runs = minutes_and_runs(totals[k])
        return {"from_code": k[0], "to_code": k[1],
                "from_name": names.get(k[0], (None,))[0], "to_name": names.get(k[1], (None,))[0],
                "minutes": int(minutes), "train_runs": runs, "trains": trains[k], "days": stats[k][0],
                "share_of_days": round(stats[k][1], 4), "minutes_per_train_run": round(minutes / runs, 2)}

    ordered = by_minutes(credible, totals)
    card_rows = cards(credible, stats, totals, trains)
    views = {
        "first_date_month": "2025-02", "last_date_month": "2026-02",
        "credible_sections": len(credible),
        "concentration": concentration(ordered, totals) | {"sections": [describe(k) for k in ordered[:20]]},
        "zones": zone_view(credible, totals, zone_of, describe),
        "months": month_view(ordered[:TOP_N], totals, describe),
        "card_rule": {"min_days": CARD_MIN_DAYS, "min_train_runs": CARD_MIN_RUNS,
                      "sections_with_card": len(card_rows),
                      "sections_without_card": len(credible) - len(card_rows)},
    }
    (reports / "officer_views.json").write_text(json.dumps(views, indent=1) + "\n")
    (reports / "section_cards.json").write_text(json.dumps(
        {"columns": ["days", "train_runs", "trains", "minutes_per_train_run", "share_of_days"],
         "cards": card_rows}, separators=(",", ":")) + "\n")
    z = views["zones"]
    print(json.dumps({"credible_sections": len(credible),
                      "concentration": {k: v for k, v in views["concentration"].items() if k != "sections"},
                      "zones": {k: v for k, v in z.items() if k != "zones"},
                      "zone_order": [(r["zone"], r["minutes"], r["minutes_per_train_run"]) for r in z["zones"]],
                      "statement": views["months"]["statement"], "card_rule": views["card_rule"]}, indent=1))


if __name__ == "__main__":
    main()
