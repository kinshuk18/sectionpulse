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
from ml import serve  # noqa: E402
from ml.bottlenecks import section_stats  # noqa: E402
from ml.build_dataset import add_context, history_by_month, make_pairs  # noqa: E402
from ml.features import FEATURES, RAW, feature_matrix  # noqa: E402


@pytest.fixture(scope="module")
def built():
    spark = get_spark("ml-test", cores=2)
    # delay = 10*month + station_no, so every value says when it was recorded
    rows = [(date(2025, m, d), "00961", s, f"S{s}", 10 * m + s)
            for m in (2, 3, 4, 12) for d in (10, 11) for s in range(1, 6)]
    stops = spark.createDataFrame(
        rows, "date date, train_no string, station_no int, station_code string, delay_min int")
    last = spark.createDataFrame([("00961", 5)], "train_no string, n_stops int")
    months = [date(2025, m, 1) for m in (2, 3, 4, 12)]
    hist = history_by_month(stops, months, date(2025, 4, 1))
    ex = add_context(make_pairs(stops, last), stops, hist)
    out = ([r.asDict() for r in hist.collect()], [r.asDict() for r in ex.collect()])
    yield out
    spark.stop()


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
