"""Bottleneck sections: persistence score and clustering of section behaviour.

.venv/bin/python -m ml.bottlenecks

persistence = share of days on which the section's mean added delay is above zero.
Observations into a run's last stop are left out (see docs/DATA.md). This is a description
of the full year of data, not a forecast, and says nothing about causes.

Sections that look like timetable or source artefacts (ml/artefacts.py) are flagged and ranked
separately.
"""
import csv
import json

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

from etl.session import ROOT
from ml import artefacts

MIN_DAYS = 30


def section_stats(section_day: pa.Table) -> pa.Table:
    n = pc.subtract(section_day["n_obs"], section_day["n_into_last_stop"])
    s = pc.subtract(section_day["sum_delay_added"], section_day["sum_delay_added_into_last_stop"])
    keep = pc.greater(n, 0)
    n, s = n.filter(keep), s.filter(keep)
    day_mean = pc.divide(s.cast(pa.float64()), n.cast(pa.float64()))
    t = pa.table({
        "from_code": section_day["from_code"].filter(keep), "to_code": section_day["to_code"].filter(keep),
        "n": n, "s": s, "day_mean": day_mean, "adds": pc.greater(day_mean, 0).cast(pa.int64()),
    })
    g = t.group_by(["from_code", "to_code"]).aggregate([
        ("n", "count"), ("n", "sum"), ("s", "sum"), ("adds", "sum"), ("day_mean", "stddev")])
    return pa.table({
        "from_code": g["from_code"], "to_code": g["to_code"],
        "n_days": g["n_count"], "n_obs": g["n_sum"],
        "persistence": pc.divide(g["adds_sum"].cast(pa.float64()), g["n_count"].cast(pa.float64())),
        "mean_added": pc.divide(g["s_sum"].cast(pa.float64()), g["n_sum"].cast(pa.float64())),
        "day_std": g["day_mean_stddev"],
    }).sort_by([("from_code", "ascending"), ("to_code", "ascending")])


def cluster(t: pa.Table):
    mean = t["mean_added"].to_numpy()
    lo, hi = np.percentile(mean, [1, 99])
    raw = np.column_stack([
        t["persistence"].to_numpy(), np.clip(mean, lo, hi),
        np.log1p(t["day_std"].to_numpy()), np.log(t["n_obs"].to_numpy() / t["n_days"].to_numpy())])
    x = (raw - raw.mean(axis=0)) / raw.std(axis=0)
    sample = np.random.default_rng(7).choice(len(x), size=min(8000, len(x)), replace=False)
    fits = {}
    for k in range(3, 7):
        model = KMeans(n_clusters=k, n_init=10, random_state=7).fit(x)
        fits[k] = (float(silhouette_score(x[sample], model.labels_[sample])), model.labels_)
    best = max(fits, key=lambda k: fits[k][0])
    return fits[best][1], {str(k): round(v[0], 4) for k, v in fits.items()}, best


def main():
    day = pq.read_table(ROOT / "data" / "processed" / "section_day", columns=[
        "from_code", "to_code", "n_obs", "sum_delay_added", "n_into_last_stop", "sum_delay_added_into_last_stop"])
    stats = section_stats(day)
    ranked = stats.filter(pc.greater_equal(stats["n_days"], MIN_DAYS))
    labels, silhouettes, best = cluster(ranked)
    ranked = ranked.append_column("cluster", pa.array(labels.astype("int32")))
    raw = ROOT / "data" / "raw"
    with open(raw / "combined_schedule.csv", encoding="utf-8", newline="") as f:
        schedule = list(csv.DictReader(f))
    stops = pq.read_table(ROOT / "data" / "processed" / "stops",
                          columns=["date", "train_no", "station_no", "station_code", "delay_min"])
    hops: dict = {}
    shares = artefacts.clock_shares(stops, artefacts.schedule_minutes(schedule), hops)
    del stops
    ranked = artefacts.add_flags(ranked, shares)
    ranked = ranked.sort_by([("persistence", "descending"), ("mean_added", "descending"),
                             ("from_code", "ascending"), ("to_code", "ascending")])
    out = ROOT / "data" / "processed" / "ml"
    out.mkdir(parents=True, exist_ok=True)
    pq.write_table(ranked, out / "sections.parquet")

    p = ranked["persistence"].to_numpy()
    clusters = []
    sub = stats.filter(pc.greater_equal(stats["n_days"], MIN_DAYS))  # same order as `labels`
    for c in range(best):
        m = labels == c
        clusters.append({"cluster": c, "sections": int(m.sum()),
                         "median_persistence": round(float(np.median(sub["persistence"].to_numpy()[m])), 3),
                         "median_mean_added": round(float(np.median(sub["mean_added"].to_numpy()[m])), 2),
                         "median_obs_per_day": round(float(np.median(
                             sub["n_obs"].to_numpy()[m] / sub["n_days"].to_numpy()[m])), 2)})
    flagged = ranked.filter(pc.is_valid(ranked["artefact"]))
    clean = ranked.filter(pc.is_null(ranked["artefact"]))
    top = ranked.slice(0, 20).to_pylist()
    pairs = [(r["from_code"], r["to_code"]) for r in top]
    obs = pq.read_table(ROOT / "data" / "processed" / "sections",
                        columns=["date", "train_no", "from_code", "to_code", "delay_from",
                                 "section_delay_added", "into_last_stop"],
                        filters=[("from_code", "in", sorted({f for f, _ in pairs})), ("into_last_stop", "=", False)])
    check = [{**{k: r[k] for k in ("mean_added", "day_std", "contradicted_share", "artefact")}, **e}
             for r, e in zip(top, artefacts.evidence(obs, schedule, pairs))]
    reasons = flagged["artefact"].to_pylist()
    report = {
        "min_days": MIN_DAYS,
        "sections_with_observations": stats.num_rows,
        "sections_ranked": ranked.num_rows,
        "sections_adding_delay_on_most_days": int((p > 0.5).sum()),
        "sections_adding_delay_on_80pct_of_days": int((p >= 0.8).sum()),
        "silhouette_by_k": silhouettes, "chosen_k": best, "clusters": clusters,
        "artefact_rules": {
            "low_variance_max_std_over_mean": artefacts.LOW_VARIANCE_CV,
            "low_variance_min_mean_added": artefacts.LOW_VARIANCE_MIN_MEAN,
            "clock_min_contradicted_share": artefacts.CLOCK_SHARE,
            "clock_min_mean_added": artefacts.CLOCK_MIN_MEAN,
            "clock_window_hops": artefacts.WINDOW},
        "clock_check": hops,
        "sections_flagged": flagged.num_rows,
        "sections_flagged_by_reason": {r: reasons.count(r) for r in sorted(set(reasons))},
        "sections_not_flagged": clean.num_rows,
        # sections adding delay on more than half their days, split by flag
        "not_flagged_adding_delay_on_most_days": int((clean["persistence"].to_numpy() > 0.5).sum()),
        "flagged_adding_delay_on_most_days": int((flagged["persistence"].to_numpy() > 0.5).sum()),
        "top_20_of_all_sections_flagged": sum(r["artefact"] is not None for r in top),
        "top_20": clean.slice(0, 20).to_pylist(),
        "top_20_flagged": flagged.slice(0, 20).to_pylist(),
        "top_20_check": check,
    }
    (ROOT / "reports" / "bottleneck_metrics.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps({k: v for k, v in report.items() if not k.startswith("top_20")}, indent=1))


if __name__ == "__main__":
    main()
