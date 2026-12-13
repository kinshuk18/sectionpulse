import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.profile_api import per_call, timers  # noqa: E402

SCRAPE = '''# TYPE http_server_requests_seconds histogram
http_server_requests_seconds_bucket{uri="/a",le="0.1"} 3
http_server_requests_seconds_count{method="GET",status="200",uri="/a"} %d
http_server_requests_seconds_sum{method="GET",status="200",uri="/a"} %f
sectionpulse_ranking_db_seconds_count %d
sectionpulse_ranking_db_seconds_sum %f
'''


def test_mean_time_is_taken_over_the_run_only():
    got = per_call(timers(SCRAPE % (10, 5.0, 4, 1.0)), timers(SCRAPE % (30, 7.0, 4, 1.0)))
    assert got == {"http_server_requests_seconds /a": {"calls": 20, "mean_ms": 100.0}}
