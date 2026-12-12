"""Tiny hand-made fixture run through the whole pipeline. Not used in any result."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from etl.pipeline import run  # noqa: E402
from etl.session import get_spark  # noqa: E402
from etl.stations import match_stations  # noqa: E402

DELAY = """date,station_no,station_name,delay,train_no
2025-03-01,3,C,30,961
2025-03-01,1,A,0,961
2025-03-01,2,B,10,961
2025-03-01,4,D,25,961
2025-03-02,1,A,5,00961
2025-03-02,3,C,9,00961
2025-03-02,4,D,7,00961
2025-03-03,1,A,-120,00961
2025-03-03,2,B,1441,00961
2025-03-03,3,C,1440,00961
2025-03-03,4,D,,00961
2025-03-04,1,A,-121,00961
2025-03-04,2,B,4,00961
2025-03-05,1,P,1,12345
2025-03-05,2,R,2,12345
"""
SCHEDULE = """station_no,station_name,distance_from_origin,arrival_day,arrival_time,departure_day,departure_time,train_no
1,A,0,1,,1,22:00,00961
2,B,10,1,23:50,1,23:55,00961
3,C,20,2,00:30,2,00:35,00961
4,D,30,3,01:00,3,,00961
1,P,0,1,,1,08:00,12345
2,Q,5,1,09:00,1,09:05,12345
3,R,9,1,10:00,1,,12345
"""
NAMES = """station_name,station_full_name,station_zone,station_address
A,ALPHA JN,NR,x
B,BETA,NR,x
"""
STATIONS = {"features": [
    {"geometry": {"type": "Point", "coordinates": [77.0, 28.0]}, "properties": {"code": "A", "name": "Alpha", "zone": "NR"}},
    {"geometry": {"type": "Point", "coordinates": [78.0, 29.0]}, "properties": {"code": "OLDB", "name": "Beta", "zone": "NR"}},
    {"geometry": None, "properties": {"code": "C", "name": "Gamma", "zone": "NR"}},
]}


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = tmp_path_factory.mktemp("etl")
    raw = root / "raw"
    raw.mkdir()
    (raw / "combined_delay.csv").write_text(DELAY)
    (raw / "combined_schedule.csv").write_text(SCHEDULE)
    (raw / "station_full_names.csv").write_text(NAMES)
    (raw / "stations.json").write_text(json.dumps(STATIONS))
    spark = get_spark("etl-test", cores=2)
    metrics = run(spark, raw, root / "out", root / "metrics.json", root / "tmp")

    def table(name):
        return [r.asDict() for r in spark.read.parquet(str(root / "out" / name)).collect()]

    yield metrics, {n: table(n) for n in ("stops", "sections", "section_day", "stations")}
    spark.stop()


def added(result, day):
    rows = [s for s in result[1]["sections"] if str(s["date"]) == day]
    return {(s["from_code"], s["to_code"]): s["section_delay_added"]
            for s in sorted(rows, key=lambda s: s["from_station_no"])}


def test_ordering_uses_station_no(result):
    assert added(result, "2025-03-01") == {("A", "B"): 10, ("B", "C"): 20, ("C", "D"): -5}


def test_multi_day_run_stays_one_run(result):
    # schedule days 1..3, one start date: sections continue across midnight
    rows = [s for s in result[1]["sections"] if str(s["date"]) == "2025-03-01"]
    assert len(rows) == 3
    assert [s["into_last_stop"] for s in sorted(rows, key=lambda s: s["from_station_no"])] == [False, False, True]


def test_missing_stop_is_not_bridged(result):
    assert added(result, "2025-03-02") == {("C", "D"): -2}


def test_delay_filter_and_no_bridging_over_dropped(result):
    metrics, tables = result
    kept = {s["delay_min"] for s in tables["stops"] if str(s["date"]) == "2025-03-03"}
    assert kept == {-120, 1440}
    assert added(result, "2025-03-03") == {}
    assert added(result, "2025-03-04") == {}
    assert metrics["rows_dropped"] == {"delay_above_max": 1, "delay_below_min": 1, "delay_missing": 1}
    assert metrics["rows_in"] == 15 == metrics["rows_kept"] + metrics["rows_dropped_total"]


def test_leading_zeros_restored(result):
    assert {s["train_no"] for s in result[1]["stops"]} == {"00961", "12345"}


def test_pair_contradicted_by_schedule_is_excluded(result):
    # route says P->R are neighbours; the schedule has Q between them
    assert added(result, "2025-03-05") == {}
    assert result[0]["section_observations_excluded_by_schedule"] == {"schedule_has_stop_between": 1}


def test_section_day_aggregate(result):
    row = next(r for r in result[1]["section_day"]
               if str(r["date"]) == "2025-03-01" and r["from_code"] == "C")
    assert (row["n_obs"], row["n_added"], row["sum_delay_added"], row["n_into_last_stop"]) == (1, 0, -5, 1)


def test_station_matching(result):
    by_code = {s["station_code"]: s for s in result[1]["stations"]}
    assert (by_code["A"]["coord_source"], by_code["A"]["lat"]) == ("code", 28.0)
    assert (by_code["B"]["coord_source"], by_code["B"]["lon"]) == ("name", 78.0)
    assert (by_code["C"]["coord_source"], by_code["C"]["lat"]) == ("none", None)


def test_ambiguous_name_is_not_matched():
    feats = [{"geometry": {"coordinates": [x, x]}, "properties": {"code": f"X{x}", "name": "Beta", "zone": "NR"}}
             for x in (1, 2)]
    assert match_stations(["B"], {"B": ("BETA", "NR")}, feats)[0][5] == "none"
