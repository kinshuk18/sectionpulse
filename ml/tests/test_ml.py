"""Leakage checks and API tests on tiny hand-made data. Nothing here feeds a result."""
import json
import sys
from datetime import date
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from etl.session import get_spark  # noqa: E402
from ml import artefacts, serve  # noqa: E402
from ml.bottlenecks import section_stats  # noqa: E402
from ml.calibration import conformal_shift  # noqa: E402
from ml.build_dataset import add_context, flag_suspect, history_by_month, make_pairs  # noqa: E402
from ml.features import FEATURES, RAW, feature_matrix  # noqa: E402


@pytest.fixture(scope="module")
def spark():
    session = get_spark("ml-test", cores=2)
    yield session
    session.stop()


@pytest.fixture(scope="module")
def built(spark):
    # delay = 10*month + station_no, so every value says when it was recorded
    rows = [(date(2025, m, d), "00961", s, f"S{s}", 10 * m + s)
            for m in (2, 3, 4, 12) for d in (10, 11) for s in range(1, 6)]
    stops = spark.createDataFrame(
        rows, "date date, train_no string, station_no int, station_code string, delay_min int")
    last = spark.createDataFrame([("00961", 5)], "train_no string, n_stops int")
    months = [date(2025, m, 1) for m in (2, 3, 4, 12)]
    hist = history_by_month(stops, months, date(2025, 4, 1))
    ex = add_context(make_pairs(stops, last), stops, hist)
    return [r.asDict() for r in hist.collect()], [r.asDict() for r in ex.collect()]


def test_history_never_includes_own_or_later_month(built):
    hist, _ = built
    for h in hist:
        latest_month_allowed = min(h["month_start"].month, 4) - 1  # train period ends before April here
        assert h["med"] // 10 <= latest_month_allowed
    assert not [h for h in hist if h["month_start"].month == 2]


def test_pairs_look_forward_and_lags_look_back(built):
    _, ex = built
    assert ex
    for e in ex:
        m = e["date"].month
        assert e["seq_tgt"] > e["seq_cur"]
        assert e["y"] == 10 * m + e["seq_tgt"]
        assert e["d_cur"] == 10 * m + e["seq_cur"]
        assert e["d_prev1"] == (None if e["seq_cur"] == 1 else e["d_cur"] - 1)
        assert e["d_prev3"] == (None if e["seq_cur"] <= 3 else e["d_cur"] - 3)
        assert e["med_tgt"] is None or e["med_tgt"] // 10 < m
    assert {e["kind"] for e in ex} == {"ahead", "destination"}


def test_feature_matrix_weekday():
    cols = {n: [1.0] for n in RAW}
    cols["date"] = [np.datetime64("2025-03-03")]  # a Monday
    assert feature_matrix(cols)[0][FEATURES.index("dow")] == 0


def test_section_stats_ignores_last_stop_observations():
    t = pa.table({"from_code": ["A", "A"], "to_code": ["B", "B"], "n_obs": [3, 2],
                  "sum_delay_added": [-4, -2], "n_into_last_stop": [1, 0],
                  "sum_delay_added_into_last_stop": [-10, 0]})
    s = section_stats(t).to_pylist()[0]
    assert (s["n_days"], s["n_obs"], s["persistence"], s["mean_added"]) == (2, 4, 0.5, 1.0)


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    d = tmp_path_factory.mktemp("models")
    x = np.random.default_rng(0).random((200, len(FEATURES)))
    for name, shift in (("p50", 1.0), ("p90", -5.0)):  # P90 below P50 on purpose: must be clipped
        m = lgb.train({"objective": "regression", "verbosity": -1}, lgb.Dataset(x, np.full(200, shift)), 1)
        m.save_model(str(d / f"{name}.txt"))
    (d / "meta.json").write_text(json.dumps({"global_median_train": 7}))
    pq.write_table(pa.Table.from_pylist(
        [{"train_no": "00961", "station_no": s, "station_code": f"S{s}", "med": 3, "p90": 9, "n": 40,
          "n_stops": 4} for s in range(1, 5)]), d / "history.parquet")
    serve.app.dependency_overrides[serve.get_predictor] = lambda: serve.Predictor(d)
    yield TestClient(serve.app)
    serve.app.dependency_overrides.clear()


def body(**kw):
    return {"train_no": "00961", "run_date": "2026-01-05",
            "observed": [{"station_no": 1, "delay_min": 0}, {"station_no": 2, "delay_min": 12}]} | kw


def test_predict_defaults_to_destination(client):
    r = client.post("/predict", json=body())
    assert r.status_code == 200
    j = r.json()
    assert (j["target_station_no"], j["carry_forward"], j["historical_median"]) == (4, 12, 3)
    assert j["p50"] == 13.0 and j["p90"] == j["p50"]
    assert "not official" in j["disclaimer"]


def test_predict_rejects_bad_input(client):
    assert client.post("/predict", json=body(train_no="99999")).status_code == 404
    assert client.post("/predict", json=body(target_station_no=2)).status_code == 422
    assert client.post("/predict", json=body(train_no="961")).status_code == 422


def test_route_listing(client):
    assert [s["station_code"] for s in client.get("/trains/00961/stops").json()] == ["S1", "S2", "S3", "S4"]


def stop_table(delays_by_day):
    rows = [(date(2025, 3, day), "00961", i + 1, f"S{i + 1}", d)
            for day, delays in delays_by_day for i, d in enumerate(delays)]
    cols = list(zip(*rows))
    return pa.table({"date": pa.array(cols[0], pa.date32()), "train_no": cols[1],
                     "station_no": pa.array(cols[2], pa.int32()), "station_code": cols[3],
                     "delay_min": pa.array(cols[4], pa.int32())})


def sched_rows(times):
    return [{"train_no": "961", "station_name": f"S{i + 1}", "arrival_time": t, "arrival_day": "1",
             "departure_time": t, "departure_day": "1", "distance_from_origin": str(5 * i)}
            for i, t in enumerate(times)]


def test_clock_rule_catches_a_reading_that_runs_time_backwards():
    sched = artefacts.schedule_minutes(sched_rows(["10:00", "10:05", "10:10", "10:15", "10:20"]))
    shares = lambda delays: {r["from_code"]: r["contradicted_share"]
                             for r in artefacts.clock_shares(stop_table([(1, delays)]), sched).to_pylist()}
    dip = shares([60, 60, 0, 60, 60])  # S3 says on time between two hour-late readings
    assert dip["S3"] == 1.0
    assert "S4" not in dip              # the hop into the last stop is left out
    assert shares([0, 0, 0, 60, 60])["S3"] == 0.0  # a sustained rise is not contradicted


def test_contradiction_does_not_cross_runs():
    linked = np.array([True, False, True, True, False])
    backwards = np.array([True, False, False, False, False])
    assert artefacts.near_contradiction(linked, backwards).tolist() == [False] * 5


def test_artefact_reasons():
    assert artefacts.reason(60, 30, 0.9) == "clock"
    assert artefacts.reason(60, 5, 0.0) == "low_variance"
    assert artefacts.reason(60, 5, 0.9) == "clock+low_variance"
    assert artefacts.reason(60, 30, 0.1) is None
    assert artefacts.reason(2, 0.1, 0.9) is None
    assert artefacts.reason(60, None, 0.0) is None


def test_conformal_shift_covers_the_requested_share():
    y = np.arange(1, 101, dtype=float)
    shift = conformal_shift(y, np.zeros(100), 0.9)
    assert shift == 91 and np.mean(y <= shift) >= 0.9
    assert conformal_shift(y, y + 5, 0.9) == -5  # an over-wide forecast is pulled in
    with pytest.raises(ValueError):
        conformal_shift(y[:5], y[:5], 0.9)


def test_service_applies_the_fitted_shift(client, tmp_path):
    predictor = serve.app.dependency_overrides[serve.get_predictor]()
    before = predictor.predict("00961", date(2026, 1, 5), {2: 12}, 4)
    predictor.p90_shift = 30.0
    after = predictor.predict("00961", date(2026, 1, 5), {2: 12}, 4)
    assert after["p50"] == before["p50"] and after["p90"] == 12 - 5 + 30


def suspects(delays_by_day, times=("10:00", "10:05", "10:10", "10:15", "10:20")):
    sched = artefacts.schedule_minutes(sched_rows(list(times)))
    found = artefacts.suspect_readings(stop_table(delays_by_day), sched).to_pylist()
    return sorted((r["date"].day, r["station_no"]) for r in found)


def test_suspect_reading_marks_both_ends_of_a_backwards_hop_only():
    # S3 says on time between two hour-late readings: S2 -> S3 goes back in time
    assert suspects([(1, [60, 60, 0, 60, 60])]) == [(1, 2), (1, 3)]
    assert suspects([(1, [0, 0, 0, 60, 60])]) == []        # a sustained rise is possible
    assert suspects([(1, [30, 27, 24, 21, 18])]) == []     # recovering slower than the timetable runs is possible
    assert suspects([(1, [60, 60, 60, 60, 0])]) == [(1, 4), (1, 5)]  # into the last stop too


def test_suspect_reading_uses_only_its_own_run_and_a_judgeable_hop():
    # day 1 ends late, day 2 starts on time: no link between them; input order does not matter
    assert suspects([(2, [0, 0, 0, 0, 0]), (1, [90, 90, 90, 90, 90])]) == []
    assert suspects([(2, [60, 60, 0, 60, 60]), (1, [0, 0, 0, 0, 0])]) == [(2, 2), (2, 3)]
    assert suspects([(1, [60, 60, 0, 60, 60])], times=("10:00", "10:05", "", "10:15", "10:20")) == []


def test_examples_are_flagged_when_any_reading_they_use_is_suspect(spark):
    keys = spark.createDataFrame([(date(2025, 3, 1), "00961", 3)],
                                 "date date, train_no string, station_no int")
    rows = [(n, date(2025, 3, 1), "00961", cur, tgt) for n, cur, tgt in (
        ("current", 3, 5), ("target", 2, 3), ("previous", 4, 5), ("third", 6, 7), ("clean", 5, 7))]
    rows.append(("other run", date(2025, 3, 2), "00961", 3, 5))
    examples = spark.createDataFrame(rows, "name string, date date, train_no string, seq_cur int, seq_tgt int")
    got = {r["name"]: r["suspect"] for r in flag_suspect(examples, keys).collect()}
    assert got == {"current": True, "target": True, "previous": True, "third": True, "clean": False,
                   "other run": False}

    origin = spark.createDataFrame([(date(2025, 3, 1), "00961", 1)], "date date, train_no string, station_no int")
    assert all(r["suspect"] for r in flag_suspect(examples.where("name != 'other run'"), origin).collect())
