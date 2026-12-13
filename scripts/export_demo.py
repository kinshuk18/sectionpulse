"""Write the read-only snapshot behind the public demo to web/public/demo/.

.venv/bin/python -m scripts.export_demo     (needs data/processed, data/raw, models and reports)

Everything written is a real output of this repo's pipeline: aggregates over the full year, the
served model's forecasts for a random sample of test-period runs, and the delay those runs
actually reported. Nothing is synthetic.
"""
import json
import random
import shutil
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
import pyarrow.parquet as pq

from etl.session import ROOT
from ml.officer_views import CARD_MIN_DAYS, CARD_MIN_RUNS

OUT = ROOT / "web" / "public" / "demo"
TEST_FIRST, TEST_LAST = date(2026, 1, 1), date(2026, 2, 28)
FIRST_DAY = date(2025, 2, 1)     # day 0 of the daily series in the card files
MAX_SECTIONS = 500               # the same ceiling as the API's ranking
RUNS, MIN_STOPS, SEED = 200, 5, 7
MAX_BYTES = 10_000_000


def write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, separators=(",", ":"), ensure_ascii=False, allow_nan=False) + "\n",
                    encoding="utf-8")


def one_decimal(x: float) -> str:
    return str(Decimal(str(x)).quantize(Decimal("0.1"), ROUND_HALF_UP))


def sentence(card: list, from_name: str, to_name: str) -> str:
    """The same words as InsightsService.sentence in the API."""
    days, runs, trains, minutes, share = card
    percent = int(Decimal(str(share * 100)).quantize(Decimal(1), ROUND_HALF_UP))
    return (f"Between {from_name} and {to_name}, a train {'made up' if minutes < 0 else 'lost'} "
            f"{one_decimal(abs(minutes))} minutes on average; delay was added on {percent}% of {days} days, "
            f"based on {runs:,} train runs by {trains} different trains.")


def ranked_sections(sections: pa.Table) -> list:
    """Credible sections (not flagged) with a large enough sample: the top MAX_SECTIONS by each of the page's
    three orders (total minutes lost, minutes per train run, share of days), so that any order the page offers
    shows the true top of the list. The page sorts them itself."""
    keep = pc.and_(pc.is_null(sections["artefact"]),
                   pc.and_(pc.greater_equal(sections["n_days"], CARD_MIN_DAYS),
                           pc.greater_equal(sections["n_obs"], CARD_MIN_RUNS)))
    rows = sections.filter(keep).to_pylist()
    orders = [lambda r: -r["mean_added"] * r["n_obs"], lambda r: -r["mean_added"], lambda r: -r["persistence"]]
    keep_keys = set()
    for order in orders:
        top = sorted(rows, key=lambda r: (order(r), r["from_code"], r["to_code"]))[:MAX_SECTIONS]
        keep_keys |= {(r["from_code"], r["to_code"]) for r in top}
    rows = [r for r in rows if (r["from_code"], r["to_code"]) in keep_keys]
    rows.sort(key=lambda r: (-r["persistence"], -r["mean_added"], r["from_code"], r["to_code"]))
    return rows


def daily_rows(pairs: set) -> tuple:
    """For each pair: month totals (all runs) and daily figures (hops into the last stop left out)."""
    t = pq.read_table(ROOT / "data" / "processed" / "section_day",
                      columns=["date", "from_code", "to_code", "n_obs", "sum_delay_added", "n_into_last_stop",
                               "sum_delay_added_into_last_stop"],
                      filters=[("from_code", "in", sorted({f for f, _ in pairs}))])
    months: dict = {}
    days: dict = {}
    for r in t.to_pylist():
        key = (r["from_code"], r["to_code"])
        if key not in pairs:
            continue
        m = months.setdefault(key, {}).setdefault(r["date"].strftime("%Y-%m"), [0, 0])
        m[0] += r["n_obs"]
        m[1] += r["sum_delay_added"]
        runs = r["n_obs"] - r["n_into_last_stop"]
        if runs > 0:
            minutes = (r["sum_delay_added"] - r["sum_delay_added_into_last_stop"]) / runs
            days.setdefault(key, []).append([(r["date"] - FIRST_DAY).days, runs, round(minutes, 1)])
    for series in days.values():
        series.sort()
    return months, days


def train_names() -> dict:
    t = pacsv.read_csv(ROOT / "data" / "raw" / "train_details.csv", convert_options=pacsv.ConvertOptions(
        column_types={"train_no": pa.string(), "train_name": pa.string()}))
    return {r["train_no"].zfill(5): r["train_name"] for r in t.to_pylist()}


def forecast_runs(predictor, names: dict) -> list:
    """RUNS test-period runs picked at random (fixed seed), each forecast from one stop passed."""
    stops = pq.read_table(ROOT / "data" / "processed" / "stops",
                          columns=["date", "train_no", "station_no", "delay_min"],
                          filters=[("date", ">=", TEST_FIRST), ("date", "<=", TEST_LAST)])
    sizes = stops.group_by(["date", "train_no"]).aggregate([("station_no", "count")])
    eligible = sorted((d, t) for d, t, n in zip(*[sizes[c].to_pylist() for c in
                                                  ("date", "train_no", "station_no_count")])
                      if n >= MIN_STOPS and t in predictor.routes)
    rng = random.Random(SEED)
    picked = sorted(rng.sample(eligible, RUNS))
    wanted = set(picked)
    subset = stops.filter(pc.is_in(stops["train_no"], value_set=pa.array(sorted({t for _, t in picked}))))
    readings: dict = {}
    for r in subset.to_pylist():
        key = (r["date"], r["train_no"])
        if key in wanted:
            readings.setdefault(key, {})[r["station_no"]] = r["delay_min"]

    runs = []
    for run_date, train_no in picked:
        delays = readings[(run_date, train_no)]
        numbers = sorted(delays)
        # a stop in the first half of the run, so that there is something left to forecast
        current = rng.choice(numbers[:max(1, len(numbers) // 2)])
        observed = {n: delays[n] for n in numbers if n <= current}
        ahead = []
        for n in (n for n in numbers if n > current):
            f = predictor.predict(train_no, run_date, observed, n)
            ahead.append([n, f["target_station_code"], f["p50"], f["p90"], delays[n]])
        runs.append({"date": run_date.isoformat(), "trainNo": train_no, "name": names.get(train_no),
                     "current": [current, predictor.routes[train_no][current]["station_code"], delays[current]],
                     "stops": ahead})
    return runs


def main():
    from ml.serve import Predictor   # the serving code itself, so the figures are the service's

    shutil.rmtree(OUT, ignore_errors=True)
    reports = ROOT / "reports"
    views = json.loads((reports / "officer_views.json").read_text())
    cards = json.loads((reports / "section_cards.json").read_text())["cards"]
    ml = json.loads((reports / "ml_metrics.json").read_text())
    stations = {r["station_code"]: r for r in pq.read_table(ROOT / "data" / "processed" / "stations").to_pylist()}
    name = lambda code: stations.get(code, {}).get("station_name") or code
    point = lambda code, axis: (None if stations.get(code, {}).get(axis) is None
                                else round(float(stations[code][axis]), 5))

    ranked = ranked_sections(pq.read_table(ROOT / "data" / "processed" / "ml" / "sections.parquet"))
    ranking = [{
        "sectionId": i, "fromCode": r["from_code"], "toCode": r["to_code"],
        "fromName": name(r["from_code"]), "toName": name(r["to_code"]), "zone": None,
        "fromLat": point(r["from_code"], "lat"), "fromLon": point(r["from_code"], "lon"),
        "toLat": point(r["to_code"], "lat"), "toLon": point(r["to_code"], "lon"),
        "days": r["n_days"], "observations": r["n_obs"], "persistence": round(r["persistence"], 4),
        "meanDelayAdded": round(r["mean_added"], 2), "cluster": r["cluster"], "artefact": None,
    } for i, r in enumerate(ranked, 1)]

    listed = {(r["fromCode"], r["toCode"]) for r in ranking}
    shown = listed | {(s["from_code"], s["to_code"]) for s in views["concentration"]["sections"]}
    with_card = {k for k in shown if f"{k[0]}|{k[1]}" in cards}
    months, days = daily_rows(shown)

    write(OUT / "ranking.json", ranking)
    write(OUT / "series.json", {str(r["sectionId"]): [[m, n, s] for m, (n, s) in
                                                     sorted(months[(r["fromCode"], r["toCode"])].items())]
                                for r in ranking})
    for f, t in sorted(with_card):
        write(OUT / "cards" / f"{f}_{t}.json",
              {"sentence": sentence(cards[f"{f}|{t}"], name(f), name(t)), "days": days[(f, t)]})
    write(OUT / "concentration.json", views["concentration"])
    write(OUT / "months.json", views["months"])

    test = ml[ml["served_model"]]["test_all_rows"]["overall"]
    runs = forecast_runs(Predictor(ROOT / "models"), train_names())
    assert all(TEST_FIRST <= date.fromisoformat(r["date"]) <= TEST_LAST for r in runs)
    write(OUT / "forecasts.json", {"testPeriod": ml["split"]["test"], "test": test, "runs": runs})

    files = [p for p in OUT.rglob("*.json")]
    total = sum(p.stat().st_size for p in files)
    print(f"{len(ranking)} sections, {len(with_card)} cards, {len(runs)} runs, "
          f"{sum(len(r['stops']) for r in runs)} forecasts; {len(files)} files, {total:,} bytes")
    if total >= MAX_BYTES:
        raise SystemExit("snapshot is over 10 MB")


if __name__ == "__main__":
    main()
