"""Numbers quoted in the README must match the reports the scripts wrote."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
README = (ROOT / "README.md").read_text()


def report(name):
    return json.loads((ROOT / "reports" / f"{name}.json").read_text())


def test_forecast_numbers():
    ml = report("ml_metrics")
    overall = ml["test"]["overall"]
    for key in ("mae_model_p50", "mae_carry_forward", "mae_historical_median"):
        assert f"{overall[key]:.2f} min" in README
    assert f"{ml['calibration']['test']['p90_coverage_before']:.1%}" in README
    assert f"{ml['calibration']['test']['p90_coverage_after']:.1%}" in README


def test_delay_meaning_evidence():
    share = {r["pos"]: r["negative_share"] for r in report("route_profile")["by_position"]}
    assert f"{share['3 last stop']:.1%}" in README
    assert f"{share['2 intermediate']:.3%}" in README


def test_unmatched_stations():
    assert f"{report('etl_metrics')['stations_unmatched']} stations have no coordinates" in README


def test_load_test_numbers():
    load = report("load_metrics")
    assert f"At {load['virtual_users']} virtual users" in README
    assert f"p95 latency was {load['latency_ms']['p(95)']:,.0f} ms" in README
    assert f"{load['requests_per_second']} requests per second" in README
