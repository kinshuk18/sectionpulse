"""Delay forecast service.

.venv/bin/uvicorn ml.serve:app --port 8000
"""
import json
import os
from datetime import date
from functools import lru_cache
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pyarrow.parquet as pq
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from ml.features import feature_matrix

ROOT = Path(__file__).resolve().parents[1]
DISCLAIMER = "Scraped third-party public data, not official CRIS/NTES/RTIS data."


class Predictor:
    def __init__(self, model_dir: Path):
        self.p50 = lgb.Booster(model_file=str(model_dir / "p50.txt"))
        self.p90 = lgb.Booster(model_file=str(model_dir / "p90.txt"))
        meta = json.loads((model_dir / "meta.json").read_text())
        self.global_median = meta["global_median_train"]
        self.p90_shift = meta.get("p90_shift_min", 0.0)  # fitted on the validation month
        self.routes: dict = {}
        for r in pq.read_table(model_dir / "history.parquet").to_pylist():
            self.routes.setdefault(r["train_no"], {})[r["station_no"]] = r

    def predict(self, train_no, run_date, observed, target):
        route = self.routes[train_no]
        n_stops = next(iter(route.values()))["n_stops"]
        cur = max(observed)
        d = observed[cur]
        here, there = route.get(cur, {}), route.get(target, {})
        nan = float("nan")
        val = lambda row, key: nan if row.get(key) is None else row[key]
        row = {
            "date": [np.datetime64(run_date, "D")], "d_cur": [d],
            "d_prev1": [observed.get(cur - 1, nan)], "d_prev3": [observed.get(cur - 3, nan)],
            "d_origin": [observed.get(1, nan)], "seq_cur": [cur], "seq_tgt": [target], "n_stops": [n_stops],
            "med_cur": [val(here, "med")], "med_tgt": [val(there, "med")],
            "p90_cur": [val(here, "p90")], "p90_tgt": [val(there, "p90")], "hist_n_tgt": [val(there, "n")],
        }
        x = feature_matrix(row)
        p50 = d + float(self.p50.predict(x)[0])
        p90 = max(d + float(self.p90.predict(x)[0]) + self.p90_shift, p50)
        med = there.get("med")
        return {
            "p50": round(p50, 1), "p90": round(p90, 1),
            "carry_forward": d,
            "historical_median": self.global_median if med is None else med,
            "history_runs": there.get("n") or 0,
            "target_station_no": target, "target_station_code": there.get("station_code"),
        }


@lru_cache
def get_predictor() -> Predictor:
    return Predictor(Path(os.environ.get("MODEL_DIR", ROOT / "models")))


class Observation(BaseModel):
    station_no: int = Field(ge=1, le=500)
    delay_min: int = Field(ge=-120, le=1440)


class PredictRequest(BaseModel):
    train_no: str = Field(pattern=r"^\d{5}$")
    run_date: date
    observed: list[Observation] = Field(min_length=1, max_length=500)
    target_station_no: int | None = Field(default=None, ge=2, le=500)


app = FastAPI(title="SectionPulse forecast", description=DISCLAIMER)


@app.get("/health")
def health():
    return {"status": "up"}


@app.get("/trains/{train_no}/stops")
def stops(train_no: str, predictor: Predictor = Depends(get_predictor)):
    route = predictor.routes.get(train_no)
    if route is None:
        raise HTTPException(404, "unknown train")
    return [{"station_no": n, "station_code": r["station_code"]} for n, r in sorted(route.items())]


@app.post("/predict")
def predict(req: PredictRequest, predictor: Predictor = Depends(get_predictor)):
    route = predictor.routes.get(req.train_no)
    if route is None:
        raise HTTPException(404, "unknown train")
    observed = {o.station_no: o.delay_min for o in req.observed}
    n_stops = next(iter(route.values()))["n_stops"]
    cur = max(observed)
    target = req.target_station_no or n_stops
    if not cur < target <= n_stops:
        raise HTTPException(422, f"target must be after stop {cur} and at most {n_stops}")
    return predictor.predict(req.train_no, req.run_date, observed, target) | {"disclaimer": DISCLAIMER}
