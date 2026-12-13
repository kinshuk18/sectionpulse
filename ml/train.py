"""Train LightGBM P50 and P90 and score them against two baselines.

.venv/bin/python -m ml.train

Two variants are trained on the output of ml.build_dataset:
  clean     suspect readings left out of history, training, early stopping and P90 calibration.
            This is the model that is saved and served.
  previous  everything used, as in the earlier run. Trained again only for comparison.
Both are scored on January-February 2026 twice: all rows, and rows that are not suspect.

The models predict the change in delay from the current stop; adding the current delay gives
the forecast (quantiles are unchanged by that shift). Early stopping uses December 2025 only;
January-February 2026 is only scored, never used to choose anything.

P90 is then shifted by one constant, the split-conformal quantile of the December residuals
(ml/calibration.py). December also did the early stopping, so it is not a fully held-out set.
"""
import json
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pyarrow.compute as pc
import pyarrow.parquet as pq

from etl.session import ROOT
from ml.calibration import conformal_shift
from ml.features import FEATURES, RAW, feature_matrix

PROCESSED = ROOT / "data" / "processed"
VARIANTS = {"clean": ("ml", True), "previous": ("ml_with_suspect", False)}
MODELS = ROOT / "models"
QUANTILES = {"p50": 0.5, "p90": 0.9}


def load(data: Path, split: str, drop_suspect: bool):
    t = pq.read_table(data / "examples" / f"split={split}", columns=RAW + ["y", "kind", "train_no", "suspect"])
    if drop_suspect:
        t = t.filter(pc.invert(t["suspect"]))
    t = t.sort_by([("date", "ascending"), ("train_no", "ascending"), ("kind", "ascending")])
    cols = {n: t[n].to_numpy(zero_copy_only=False) for n in RAW + ["y", "kind", "suspect"]}
    x = feature_matrix(cols)
    return x, cols["y"].astype("float32"), cols


def pinball(y, pred, q):
    d = y - pred
    return float(np.mean(np.maximum(q * d, (q - 1) * d)))


def scores(y, carry, hist, hist_p90, p50, p90, mask):
    y, carry, hist, hist_p90, p50, p90 = (a[mask] for a in (y, carry, hist, hist_p90, p50, p90))
    mae = lambda p: round(float(np.mean(np.abs(y - p))), 3)
    return {
        "n": int(mask.sum()),
        "mae_model_p50": mae(p50), "mae_carry_forward": mae(carry), "mae_historical_median": mae(hist),
        "p90_coverage_model": round(float(np.mean(y <= p90)), 4),
        "p90_coverage_historical_p90": round(float(np.mean(y <= hist_p90)), 4),
        "pinball90_model": round(pinball(y, p90, 0.9), 3),
        "pinball90_historical_p90": round(pinball(y, hist_p90, 0.9), 3),
    }


def evaluate(y, carry, med, hp90, p50, p90, p90_cal, cols, rows):
    """Scores on the chosen rows. P90 figures named *_calibrated include the December shift."""
    k = cols["seq_tgt"] - cols["seq_cur"]
    ahead = cols["kind"] == "ahead"

    def block(mask):
        mask = mask & rows
        out = scores(y, carry, med, hp90, p50, p90, mask)
        out["p90_coverage_model_calibrated"] = round(float(np.mean(y[mask] <= p90_cal[mask])), 4)
        out["pinball90_model_calibrated"] = round(pinball(y[mask], p90_cal[mask], 0.9), 3)
        return out

    return {"overall": block(np.ones(len(y), bool)), "destination": block(~ahead), "ahead": block(ahead),
            "by_stops_ahead": {str(h): block(ahead & (k == h)) for h in sorted(set(k[ahead].tolist()))}}


def train_variant(name: str) -> tuple:
    folder, drop = VARIANTS[name]
    data = PROCESSED / folder
    meta = json.loads((data / "meta.json").read_text())
    x_tr, y_tr, _ = load(data, "train", drop)
    x_va, y_va, c_va = load(data, "val", drop)
    base_tr, base_va = x_tr[:, 0], x_va[:, 0]  # d_cur
    assert FEATURES[0] == "d_cur"
    models, rounds = {}, {}
    for quantile, q in QUANTILES.items():
        params = {"objective": "quantile", "alpha": q, "metric": "quantile", "learning_rate": 0.05,
                  "num_leaves": 127, "min_data_in_leaf": 500, "feature_fraction": 0.9,
                  "num_threads": 6, "seed": 7, "deterministic": True, "force_row_wise": True, "verbosity": -1}
        dtr = lgb.Dataset(x_tr, y_tr - base_tr, feature_name=FEATURES, free_raw_data=False)
        dva = lgb.Dataset(x_va, y_va - base_va, reference=dtr)
        m = lgb.train(params, dtr, num_boost_round=1500, valid_sets=[dva],
                      callbacks=[lgb.early_stopping(50, verbose=False), lgb.log_evaluation(500)])
        models[quantile], rounds[quantile] = m, m.best_iteration
        print(name, quantile, "best iteration", m.best_iteration, flush=True)

    gm = meta["global_median_train"]

    def forecasts(x, c):
        carry = x[:, 0].astype("float64")
        med, hp90 = c["med_tgt"].astype("float64"), c["p90_tgt"].astype("float64")
        no_hist = np.isnan(med)
        p50 = carry + models["p50"].predict(x)
        p90 = np.maximum(carry + models["p90"].predict(x), p50)
        return carry, np.where(no_hist, gm, med), np.where(np.isnan(hp90), gm, hp90), p50, p90, no_hist

    # the shift comes from December only
    y = y_va.astype("float64")
    *_, p50, p90, _ = forecasts(x_va, c_va)
    shift = conformal_shift(y, p90, QUANTILES["p90"])
    calibration = {"fitted_on": "December 2025" + (", rows that are not suspect" if drop else ", all rows"),
                   "rows": len(y), "shift_min": round(shift, 3),
                   "december_coverage_before": round(float(np.mean(y <= p90)), 4),
                   "december_coverage_after": round(float(np.mean(y <= np.maximum(p90 + shift, p50))), 4)}

    x, y_te, c = load(data, "test", False)
    y = y_te.astype("float64")
    carry, med, hp90, p50, p90, no_hist = forecasts(x, c)
    args = (y, carry, med, hp90, p50, p90, np.maximum(p90 + shift, p50), c)
    suspect = c["suspect"].astype(bool)
    gain = dict(zip(FEATURES, models["p50"].feature_importance("gain").tolist()))
    total = sum(gain.values())
    report = {
        "rows": {"train": len(y_tr), "val": len(y_va), "test_all": len(y), "test_not_suspect": int((~suspect).sum())},
        "best_iteration": rounds,
        "calibration": calibration,
        "test_all_rows": evaluate(*args, np.ones(len(y), bool)),
        "test_not_suspect_rows": evaluate(*args, ~suspect),
        "test_suspect_rows": evaluate(*args, suspect),
        "share_of_test_without_history": round(float(no_hist.mean()), 4),
        "p50_gain_share": {n: round(v / total, 4) for n, v in sorted(gain.items(), key=lambda kv: -kv[1])},
    }
    return report, models, {"global_median_train": gm, "p90_shift_min": shift}


def main():
    t0 = time.time()
    counts = json.loads((PROCESSED / "suspect_counts.json").read_text())
    report = {"split": {"train": "2025-02-08..2025-11-30", "val": "2025-12", "test": "2026-01-01..2026-02-07"},
              "note": "sampled examples: one k-ahead and one destination pair per run",
              "features": FEATURES,
              "suspect_rule": {
                  "reading": "the hop from the previous stop or to the next stop of the same run goes "
                             "backwards in scheduled time plus reported delay",
                  "example": "any reading it uses is suspect: current, target, previous, third previous, origin",
              } | counts,
              "served_model": "clean"}
    report["clean"], models, meta = train_variant("clean")
    report["previous"], _, _ = train_variant("previous")
    report["train_seconds"] = round(time.time() - t0, 1)
    (ROOT / "reports" / "ml_metrics.json").write_text(json.dumps(report, indent=1) + "\n")

    # everything the service needs sits next to the models
    MODELS.mkdir(exist_ok=True)
    for quantile, m in models.items():
        m.save_model(str(MODELS / f"{quantile}.txt"), num_iteration=m.best_iteration)
    pq.write_table(pq.read_table(PROCESSED / "ml" / "serving_history"), MODELS / "history.parquet")
    (MODELS / "meta.json").write_text(json.dumps(meta) + "\n")
    for name in VARIANTS:
        for rows in ("test_all_rows", "test_not_suspect_rows"):
            print(name, rows, json.dumps(report[name][rows]["overall"]))


if __name__ == "__main__":
    main()
