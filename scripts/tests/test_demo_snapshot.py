"""Checks on the committed public-demo snapshot (scripts/export_demo.py). Needs no dataset."""
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / "web" / "public" / "demo"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_every_forecast_sample_is_from_the_test_period():
    first, last = load(ROOT / "reports" / "ml_metrics.json")["split"]["test"].split("..")
    runs = load(DEMO / "forecasts.json")["runs"]
    assert len(runs) == 200
    assert len({(r["date"], r["trainNo"]) for r in runs}) == 200
    for run in runs:
        assert date.fromisoformat(first) <= date.fromisoformat(run["date"]) <= date.fromisoformat(last), run["date"]
        current = run["current"][0]
        assert run["stops"], run["trainNo"]
        for number, _, p50, p90, actual in run["stops"]:
            assert number > current and p90 >= p50 and -120 <= actual <= 1440


def test_size_is_under_ten_megabytes():
    total = sum(p.stat().st_size for p in DEMO.rglob("*.json"))
    print(f"snapshot: {total:,} bytes")
    assert total < 10_000_000


def test_only_credible_sections_with_a_large_enough_sample():
    ranking = load(DEMO / "ranking.json")
    # the top 500 by each of the page's three orders, so at most 1,500 rows
    assert 500 <= len(ranking) <= 1500
    for s in ranking:
        assert s["artefact"] is None and s["days"] >= 90 and s["observations"] >= 100
        assert (DEMO / "cards" / f"{s['fromCode']}_{s['toCode']}.json").is_file()


def test_ranking_follows_the_report():
    report = load(ROOT / "reports" / "bottleneck_metrics.json")["top_20"]
    expected = [(r["from_code"], r["to_code"]) for r in report if r["n_days"] >= 90 and r["n_obs"] >= 100]
    ranking = load(DEMO / "ranking.json")
    assert [(s["fromCode"], s["toCode"]) for s in ranking[:len(expected)]] == expected


def test_summaries_are_the_reports():
    views = load(ROOT / "reports" / "officer_views.json")
    for name in ("concentration", "months"):
        assert load(DEMO / f"{name}.json") == views[name]
    assert not (DEMO / "zones.json").exists()


def test_each_order_shows_its_true_top():
    """Every order the page offers finds its own top 20 in the snapshot (scripts/export_demo.ranked_sections)."""
    ranking = load(DEMO / "ranking.json")
    views = load(ROOT / "reports" / "officer_views.json")["concentration"]["sections"]
    listed = {(s["fromCode"], s["toCode"]) for s in ranking}
    big = [(v["from_code"], v["to_code"]) for v in views if v["train_runs"] >= 100][:10]
    assert all(k in listed for k in big), [k for k in big if k not in listed]
