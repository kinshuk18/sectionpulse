"""Print the figures used in resume text, each with its source file and key, plus derived reductions.

python3 -m scripts.resume_numbers

Every value is read from reports/*.json at run time; derived values show their formula.
"""
import json
from pathlib import Path

REPORTS = Path(__file__).resolve().parent.parent / "reports"


FIGURES = [
    ("records in", "etl_metrics.json", "rows_in"),
    ("records kept after cleaning", "etl_metrics.json", "rows_kept"),
    ("stretches ranked (30+ days)", "bottleneck_metrics.json", "sections_ranked"),
    ("stretches flagged as likely source errors", "bottleneck_metrics.json", "sections_flagged"),
    ("stretches not flagged", "bottleneck_metrics.json", "sections_not_flagged"),
    ("test forecasts", "ml_metrics.json", "clean.test_all_rows.overall.n"),
    ("forecast MAE, model P50 (min)", "ml_metrics.json", "clean.test_all_rows.overall.mae_model_p50"),
    ("forecast MAE, carry-forward baseline (min)", "ml_metrics.json", "clean.test_all_rows.overall.mae_carry_forward"),
    ("forecast MAE, historical median (min)", "ml_metrics.json", "clean.test_all_rows.overall.mae_historical_median"),
    ("P90 coverage, calibrated", "ml_metrics.json", "clean.test_all_rows.overall.p90_coverage_model_calibrated"),
    ("fact rows loaded into Oracle", "db_metrics.json", "rows_loaded.fact_section_day"),
    ("fact table partitions", "db_metrics.json", "fact_partitions"),
    ("Oracle ranking query, before tuning (ms)", "db_metrics.json", "before_tuning.ranking.median_ms"),
    ("Oracle ranking query, after tuning (ms)", "db_metrics.json", "after_tuning.ranking.median_ms"),
    ("Oracle series query, before tuning (ms)", "db_metrics.json", "before_tuning.section_series.median_ms"),
    ("Oracle series query, after tuning (ms)", "db_metrics.json", "after_tuning.section_series.median_ms"),
    ("API p95 before ranking cache (ms)", "load_metrics.json", "before.latency_ms.p(95)"),
    ("API p95 after ranking cache (ms)", "load_metrics.json", "after.latency_ms.p(95)"),
    ("k6 virtual users", "load_metrics.json", "after.virtual_users"),
]


def get_key(file: str, key: str):
    # keys such as "p(95)" contain no dots, so split only on dots outside parentheses
    value = json.loads((REPORTS / file).read_text())
    for part in key.split("."):
        value = value[part]
    return value


def main():
    rows = [(label, get_key(f, k), f, k) for label, f, k in FIGURES]
    v = {k: val for _, val, _, k in rows}
    mae, base = v["clean.test_all_rows.overall.mae_model_p50"], v["clean.test_all_rows.overall.mae_carry_forward"]
    rows.append(("MAE reduction vs carry-forward (%)", round(100 * (base - mae) / base, 1),
                 "derived", "100*(mae_carry_forward-mae_model_p50)/mae_carry_forward"))
    before, after = v["before_tuning.ranking.median_ms"], v["after_tuning.ranking.median_ms"]
    rows.append(("Oracle ranking query speed-up (x)", round(before / after, 1), "derived", "before/after median_ms"))
    p_before, p_after = v["before.latency_ms.p(95)"], v["after.latency_ms.p(95)"]
    rows.append(("API p95 reduction (%)", round(100 * (p_before - p_after) / p_before, 1), "derived",
                 "100*(before-after)/before p(95)"))
    print("| Figure | Value | Source file | Key |\n|---|---|---|---|")
    for label, val, f, k in rows:
        print(f"| {label} | {val} | {f} | {k} |")


if __name__ == "__main__":
    main()
