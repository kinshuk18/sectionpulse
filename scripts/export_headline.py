"""Write web/public/headline.json: the few figures the web app shows, read from reports/*.json.

python3 -m scripts.export_headline           write the file
python3 -m scripts.export_headline --check   fail if the file differs from what the reports give

Both the demo and the full app read this file, so the page never holds a figure typed by hand.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "web" / "public" / "headline.json"


def headline() -> dict:
    reports = ROOT / "reports"
    etl = json.loads((reports / "etl_metrics.json").read_text())
    bottlenecks = json.loads((reports / "bottleneck_metrics.json").read_text())
    ml = json.loads((reports / "ml_metrics.json").read_text())
    served = ml[ml["served_model"]]
    test = served["test_all_rows"]["overall"]
    clean = served["test_not_suspect_rows"]["overall"]
    return {
        "recordsAnalysed": etl["rows_kept"],
        "recordsIn": etl["rows_in"],
        "stretchesRanked": bottlenecks["sections_ranked"],
        "credibleStretches": bottlenecks["sections_not_flagged"],
        "flaggedStretches": bottlenecks["sections_flagged"],
        "testPeriod": ml["split"]["test"],
        "test": {k: test[k] for k in ("n", "mae_model_p50", "mae_carry_forward", "mae_historical_median",
                                      "p90_coverage_model_calibrated")},
        "testClean": {k: clean[k] for k in ("n", "mae_model_p50", "mae_carry_forward", "mae_historical_median",
                                            "p90_coverage_model_calibrated")},
    }


def main() -> None:
    text = json.dumps(headline(), indent=1) + "\n"
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != text:
            raise SystemExit(f"{OUT.relative_to(ROOT)} is out of date: run python3 -m scripts.export_headline")
        print("headline.json matches reports")
        return
    OUT.write_text(text)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
