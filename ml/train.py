"""Train LightGBM P50 and P90 and score them against two baselines.

.venv/bin/python -m ml.train

The models predict the change in delay from the current stop; adding the current delay gives
the forecast (quantiles are unchanged by that shift). Early stopping uses December 2025 only;
January-February 2026 is only scored, never used to choose anything.

P90 is then shifted by one constant, the split-conformal quantile of the December residuals
(ml/calibration.py). December also did the early stopping, so it is not a fully held-out set.
"""
import json
import time

import lightgbm as lgb
import numpy as np
import pyarrow.parquet as pq

from etl.session import ROOT
from ml.calibration import conformal_shift
from ml.features import FEATURES, RAW, feature_matrix

DATA = ROOT / "data" / "processed" / "ml"
MODELS = ROOT / "models"
QUANTILES = {"p50": 0.5, "p90": 0.9}


def load(split: str):
    t = pq.read_table(DATA / "examples" / f"split={split}", columns=RAW + ["y", "kind", "train_no"])
    t = t.sort_by([("date", "ascending"), ("train_no", "ascending"), ("kind", "ascending")])
    cols = {n: t[n].to_numpy(zero_copy_only=False) for n in RAW + ["y", "kind"]}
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


def main():
    t0 = time.time()
    meta = json.loads((DATA / "meta.json").read_text())
    x_tr, y_tr, c_tr = load("train")
    x_va, y_va, c_va = load("val")
    base_tr, base_va = x_tr[:, 0], x_va[:, 0]  # d_cur
    assert FEATURES[0] == "d_cur"
    MODELS.mkdir(exist_ok=True)
    models, rounds = {}, {}
    for name, q in QUANTILES.items():
        params = {"objective": "quantile", "alpha": q, "metric": "quantile", "learning_rate": 0.05,
                  "num_leaves": 127, "min_data_in_leaf": 500, "feature_fraction": 0.9,
                  "num_threads": 6, "seed": 7, "deterministic": True, "force_row_wise": True, "verbosity": -1}
        dtr = lgb.Dataset(x_tr, y_tr - base_tr, feature_name=FEATURES, free_raw_data=False)
        dva = lgb.Dataset(x_va, y_va - base_va, reference=dtr)
        m = lgb.train(params, dtr, num_boost_round=1500, valid_sets=[dva],
                      callbacks=[lgb.early_stopping(50, verbose=False), lgb.log_evaluation(200)])
        m.save_model(str(MODELS / f"{name}.txt"), num_iteration=m.best_iteration)
        models[name], rounds[name] = m, m.best_iteration
        print(name, "best iteration", m.best_iteration, flush=True)

    report = {"split": {"train": "2025-02-08..2025-11-30", "val": "2025-12", "test": "2026-01-01..2026-02-07"},
              "rows": {"train": len(y_tr), "val": len(y_va)}, "best_iteration": rounds,
              "features": FEATURES,
              "note": "sampled examples: one k-ahead and one destination pair per run"}
    gm = meta["global_median_train"]
    shift, calibration = None, {}
    for split in ("val", "test"):  # val first: the shift is fitted there
        x, y, c = (x_va, y_va, c_va) if split == "val" else load("test")
        carry = x[:, 0].astype("float64")
        med, hp90 = c["med_tgt"].astype("float64"), c["p90_tgt"].astype("float64")
        no_hist = np.isnan(med)
        med = np.where(no_hist, gm, med)
        hp90 = np.where(np.isnan(hp90), gm, hp90)
        p50 = carry + models["p50"].predict(x)
        p90 = np.maximum(carry + models["p90"].predict(x), p50)
        if shift is None:
            shift = conformal_shift(y, p90, QUANTILES["p90"])
        p90_cal = np.maximum(p90 + shift, p50)
        calibration[split] = {
            "p90_coverage_before": round(float(np.mean(y <= p90)), 4),
            "p90_coverage_after": round(float(np.mean(y <= p90_cal)), 4),
            "pinball90_before": round(pinball(y.astype("float64"), p90, 0.9), 3),
            "pinball90_after": round(pinball(y.astype("float64"), p90_cal, 0.9), 3),
            "p90_coverage_after_destination": round(float(np.mean((y <= p90_cal)[c["kind"] == "destination"])), 4),
            "p90_coverage_after_ahead": round(float(np.mean((y <= p90_cal)[c["kind"] == "ahead"])), 4),
        }
        args = (y.astype("float64"), carry, med, hp90, p50, p90)
        k = c["seq_tgt"] - c["seq_cur"]
        ahead = c["kind"] == "ahead"
        block = {"overall": scores(*args, np.ones(len(y), bool)),
                 "destination": scores(*args, ~ahead),
                 "ahead": scores(*args, ahead),
                 "by_stops_ahead": {str(h): scores(*args, ahead & (k == h)) for h in sorted(set(k[ahead].tolist()))},
                 "share_without_history": round(float(no_hist.mean()), 4)}
        if split == "test":
            report["rows"]["test"] = len(y)
        report[split] = block
    report["calibration"] = {"method": "split conformal, one constant added to P90", "fitted_on": "val",
                             "target_coverage": QUANTILES["p90"], "shift_min": round(shift, 3),
                             "note": "the val/test blocks above are the uncalibrated model"} | calibration
    gain = dict(zip(FEATURES, models["p50"].feature_importance("gain").tolist()))
    total = sum(gain.values())
    report["p50_gain_share"] = {n: round(v / total, 4) for n, v in sorted(gain.items(), key=lambda kv: -kv[1])}
    report["train_seconds"] = round(time.time() - t0, 1)
    (ROOT / "reports" / "ml_metrics.json").write_text(json.dumps(report, indent=1) + "\n")

    # everything the service needs sits next to the models
    pq.write_table(pq.read_table(DATA / "serving_history"), MODELS / "history.parquet")
    (MODELS / "meta.json").write_text(json.dumps({"global_median_train": gm, "p90_shift_min": shift}) + "\n")
    print(json.dumps(report["test"]["overall"], indent=1))
    print(json.dumps(report["calibration"], indent=1))


if __name__ == "__main__":
    main()
