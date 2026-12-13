"""Numbers quoted in the README must match the reports the scripts wrote."""
import json
from pathlib import Path

import pytest

from scripts import check_doc_numbers

ROOT = Path(__file__).resolve().parents[2]
README = (ROOT / "README.md").read_text()


def report(name):
    return json.loads((ROOT / "reports" / f"{name}.json").read_text())


def test_every_readme_number_is_in_a_report():
    assert check_doc_numbers.unmatched(README, check_doc_numbers.report_values()) == []


def test_checker_rounds_half_up_and_reads_percentages():
    values = [10.665, 0.897, 2820.7]
    assert check_doc_numbers.unmatched("MAE 10.67, coverage 89.7%, p95 2,821 ms or 2,820.7 ms", values) == []
    assert check_doc_numbers.unmatched("MAE 10.68 and 12%", values) == ["10.68", "12%"]
    # code, link targets and figures glued to letters are not claims
    assert check_doc_numbers.unmatched("`port 8000` [x](a/b-77.md) P90 k6\n```\n99\n```", values) == []


def test_forecast_numbers():
    served = report("ml_metrics")["clean"]
    for rows in ("test_all_rows", "test_not_suspect_rows"):
        overall = served[rows]["overall"]
        for key in ("mae_model_p50", "mae_carry_forward", "mae_historical_median"):
            assert f"{overall[key]:.2f}" in README, (rows, key)
        assert f"{overall['p90_coverage_model_calibrated']:.1%}" in README, rows


def test_bottleneck_counts():
    b = report("bottleneck_metrics")
    for key in ("sections_ranked", "sections_not_flagged", "sections_flagged",
                "not_flagged_adding_delay_on_most_days", "flagged_adding_delay_on_most_days"):
        assert f"{b[key]:,}" in README, key


def test_delay_meaning_evidence():
    share = {r["pos"]: r["negative_share"] for r in report("route_profile")["by_position"]}
    assert f"{share['3 last stop']:.1%}" in README
    assert f"{share['2 intermediate']:.3%}" in README


def test_unmatched_stations():
    assert f"{report('etl_metrics')['stations_unmatched']} stations" in README


def test_load_test_numbers():
    runs = report("load_metrics")
    # newest run quoted: after the ranking cache if measured, else the single earlier run
    load = runs.get("after") or runs.get("earlier_run") or runs
    assert f"{load['virtual_users']} simulated users" in README
    assert f"{load['latency_ms']['p(95)']:,.1f} ms" in README
    if "before" in runs:
        assert f"{runs['before']['latency_ms']['p(95)']:,.1f} ms" in README


def test_summary_numbers_sit_next_to_the_right_claim():
    v = report("officer_views")
    c, z = v["concentration"], v["zones"]
    for n in (10, 20):
        top = c[f"top_{n}"]
        assert f"{top['share']:.1%}" in README
        assert f"{top['train_runs']:,} train runs" in README
    for s in c["sections"][:3]:
        row = f"| {s['from_name']} → {s['to_name']} | {s['minutes_per_train_run']:.1f} | {s['train_runs']:,} |"
        assert row in README
    for r in sorted(v["months"]["overall"], key=lambda r: -r["minutes_per_train_run"])[:3]:
        assert f"{r['label']} ({r['minutes_per_train_run']:.1f} min)" in README
    assert f"{z['station_match_rate']:.1%} of stations" in README
    assert f"{z['sections_included']:,} sections are placed and {z['sections_left_out']:,} are left out" in README
    assert f"only {z['top_20_sections_included']} of the top 20" in README
    for r in z["zones"][:3]:
        assert f"| {r['zone']} | {r['minutes']:,} | {r['sections']:,} |" in README
    rule = v["card_rule"]
    assert f"{rule['sections_with_card']:,} sections have one and {rule['sections_without_card']:,} do not" in README


@pytest.mark.parametrize("name", ["HANDOUT.md", "DEMO.md"])
def test_handout_and_demo_numbers_are_in_a_report(name):
    text = (ROOT / "docs" / name).read_text()
    assert check_doc_numbers.unmatched(text, check_doc_numbers.report_values()) == []
