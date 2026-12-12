# Models and bottlenecks

Scraped third-party public data, not official CRIS/NTES/RTIS data. Numbers come from `reports/ml_metrics.json` (`python -m ml.train`) and `reports/bottleneck_metrics.json` (`python -m ml.bottlenecks`).

## Forecast
Given the delays at the stops a run has passed, predict the delay k stops ahead or at the destination.

- LightGBM quantile models for P50 and P90, trained on the change from the current delay.
- Split by run start date: train 2025-02-08 to 2025-11-30, validate December 2025, test 2026-01-01 to 2026-02-07.
- Examples are a sample: per run, one pair k stops ahead (k in 1, 2, 3, 5, 10) and one pair to the destination. Train 2,885,900, validation 298,225, test 363,351.
- Historical features for a run use only months before it; validation and test use history frozen at 2025-11-30. `ml/tests` checks both.
- The route (stop list and length) is taken from the whole dataset, treated as timetable knowledge.

### Test results (Jan-Feb 2026), MAE in minutes
| Predictions | n | P50 model | Current delay carries forward | Historical median | P90 coverage |
|---|---|---|---|---|---|
| all | 363,351 | 15.90 | 22.93 | 28.07 | 86.2% |
| destination | 186,305 | 20.27 | 30.06 | 31.07 | 86.2% |
| 1 stop ahead | 38,076 | 5.96 | 8.21 | 22.82 | 86.9% |
| 2 stops ahead | 37,715 | 8.55 | 11.42 | 23.48 | 86.0% |
| 3 stops ahead | 36,902 | 10.67 | 14.45 | 24.94 | 86.0% |
| 5 stops ahead | 35,424 | 13.89 | 18.75 | 25.77 | 86.2% |
| 10 stops ahead | 28,929 | 19.58 | 27.31 | 28.50 | 85.6% |

### Limits
- **P90 still under-covers slightly** after calibration (below).
- The P50 model was still improving when it reached the 1,500-round cap.
- One test period of about five weeks in winter. Other seasons are untested.

## P90 calibration
The table above is the uncalibrated model. A split-conformal shift of +3.07 min, the quantile of the December residuals, is then added to P90. One global constant, chosen before looking at test.

| P90 coverage | validation (Dec 2025) | test (Jan-Feb 2026) |
|---|---|---|
| before | 86.8% | 86.2% |
| after | 90.0% (by construction) | **89.7%** |

Test coverage is still under 90% (destination forecasts 89.2%, k-stops-ahead 90.1%). The shift was not retuned to close the gap, since that would use test data. December also did the early stopping, so it is not a fully held-out calibration set, and the conformal guarantee assumes December and Jan-Feb behave alike, which they need not.

## Bottleneck sections
- persistence = share of days on which the section's mean added delay is above zero.
- Observations into a run's last stop are excluded (they mix arrival and departure delay).
- Sections need at least 30 days: 28,497 of 29,146 qualify. 15,392 add delay on more than half of their days.
- KMeans on persistence, mean added minutes, day-to-day spread and observations per day. k = 5 has the best silhouette (0.297), which is weak structure: treat the clusters as a rough grouping.
- Descriptive over the whole year. It is not a forecast and says nothing about causes.

**Artefacts.** 1,066 ranked sections are flagged `likely timetable artefact` and ranked separately, including 18 of the 20 that would otherwise top the list. See "Are the top bottlenecks real?" in [DATA.md](DATA.md). The clusters are still computed over all ranked sections.

## Service
    .venv/bin/uvicorn ml.serve:app --port 8000

`POST /predict` with `train_no`, `run_date`, `observed` (stop number and delay for stops passed) and an optional `target_station_no`. `GET /trains/{train_no}/stops` lists the route.
