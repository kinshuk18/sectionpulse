import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.load_test import report  # noqa: E402


def test_summary_is_reduced_to_the_reported_figures():
    trend = {"values": {"med": 1.04, "p(90)": 2, "p(95)": 3.06, "p(99)": 4, "max": 5, "avg": 9}}
    metrics = {"http_req_duration": trend,
               "http_reqs": {"values": {"count": 10, "rate": 2.04}},
               "http_req_failed": {"values": {"rate": 0}}} | {
        f"http_req_duration{{endpoint:{e}}}": trend for e in ("ranking", "series", "train", "forecast")}
    r = report({"metrics": metrics}, 50, "2m")
    assert (r["virtual_users"], r["requests"], r["latency_ms"]["p(95)"], r["forecast_fallbacks"]) == (50, 10, 3.1, 0)
    assert set(r["latency_ms_by_endpoint"]) == {"ranking", "series", "train", "forecast"}
