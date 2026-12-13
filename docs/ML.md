# Models and bottlenecks

Scraped third-party public data, not official NTES/RTIS data. Numbers come from `reports/ml_metrics.json` (`python -m ml.train`) and `reports/bottleneck_metrics.json` (`python -m ml.bottlenecks`).

## Forecast
Given the delays at the stops a run has passed, predict the delay k stops ahead or at the destination.

- LightGBM quantile models for P50 and P90, trained on the change from the current delay.
- Split by run start date: train 2025-02-08 to 2025-11-30, validate December 2025, test 2026-01-01 to 2026-02-07.
- Examples are a sample: per run, one pair k stops ahead (k in 1, 2, 3, 5, 10) and one pair to the destination. Sampled examples: train 2,885,900, validation 298,225, test 363,351.
- Historical features for a run use only months before it; validation and test use history frozen at 2025-11-30. `ml/tests` checks both.
- The route (stop list and length) is taken from the whole dataset, treated as timetable knowledge.

## Suspect readings and the two models
A reading is **suspect** if the hop from the previous stop of its run, or to the next stop, goes backwards in scheduled time plus reported delay (`ml/artefacts.py`, `suspect_readings`). Both ends of such a hop are marked, because the check cannot say which one is wrong. The rule uses only the run's own readings and the timetable: no model output, no errors, no test results, and no threshold to tune.

- Suspect readings: 1,120,818 of 29,671,081 in train, 128,341 of 3,087,168 in December, 175,098 of 3,781,110 in test.
- An example is suspect if any reading it uses (current, target, previous, third previous, origin) is suspect.

Two models are trained (`ml/train.py`):

| | clean (served) | previous |
|---|---|---|
| history, training rows, early stopping, P90 calibration | suspect readings and examples left out | everything used |
| training / December examples | 2,677,309 / 274,143 | 2,885,900 / 298,225 |
| P90 shift fitted on December | +3.156 min | +3.074 min |

Both are scored on all 363,351 test examples, and on the 328,336 that use no suspect reading ("clean test"). The clean-test filter looks at the target and the next stop, which are not known at prediction time, so it is an evaluation lens, not something a live system could apply.

### Served model, test (Jan-Feb 2026), MAE in minutes
P90 coverage is shown before and after the December shift.

| All test examples | n | P50 model | Current delay carries forward | Historical median | P90 before | P90 after |
|---|---|---|---|---|---|---|
| all | 363,351 | 16.27 | 22.93 | 28.28 | 86.2% | 89.65% |
| destination | 186,305 | 20.57 | 30.06 | 31.14 | 86.6% | 89.6% |
| 1 stop ahead | 38,076 | 6.39 | 8.21 | 23.14 | 86.9% | 92.1% |
| 2 stops ahead | 37,715 | 8.95 | 11.42 | 23.81 | 85.8% | 90.3% |
| 3 stops ahead | 36,902 | 11.12 | 14.45 | 25.29 | 85.5% | 89.5% |
| 5 stops ahead | 35,424 | 14.31 | 18.75 | 26.14 | 85.4% | 88.7% |
| 10 stops ahead | 28,929 | 20.13 | 27.30 | 28.96 | 84.7% | 87.4% |

| Clean test examples | n | P50 model | Current delay carries forward | Historical median | P90 before | P90 after |
|---|---|---|---|---|---|---|
| all | 328,336 | 15.56 | 22.15 | 27.97 | 86.1% | 89.73% |
| destination | 166,886 | 20.09 | 29.30 | 31.16 | 86.1% | 89.2% |
| 1 stop ahead | 35,036 | 5.36 | 7.23 | 22.37 | 87.6% | 92.9% |
| 2 stops ahead | 34,385 | 8.08 | 10.64 | 23.07 | 86.2% | 90.8% |
| 3 stops ahead | 33,643 | 10.20 | 13.71 | 24.68 | 85.8% | 89.9% |
| 5 stops ahead | 32,268 | 13.56 | 18.32 | 25.59 | 85.9% | 89.3% |
| 10 stops ahead | 26,118 | 19.57 | 27.23 | 28.69 | 85.4% | 88.0% |

### Previous model, for comparison
| | n | P50 model | P90 after |
|---|---|---|---|
| all test | 363,351 | 15.90 | 89.7% |
| clean test | 328,336 | 15.54 | 89.5% |

**Leaving suspect readings out did not improve accuracy.** The served model is worse on all test examples (16.27 against 15.90) and about level on clean ones (15.56 against 15.54). It was kept as the served model because it does not learn from readings known to contradict their neighbours; that is a judgement, not a measured gain.

### Limits
- **P90 still under-covers slightly** after calibration, and more so further ahead.
- The P50 model stopped at or near the 1,500-round cap (1,497 rounds), so it may still have been improving.
- One test period of about five weeks in winter. Other seasons are untested.
- Errors are measured against the source's figures, including suspect ones, not against the true train position.

## P90 calibration
A split-conformal shift, the quantile of the December residuals, is added to P90 as one global constant. It is fitted on December only (for the served model, December examples that are not suspect) and chosen before looking at test. December coverage is 86.8% before and 90.0% after, by construction.

Test coverage is still under 90%. The shift was not retuned to close the gap, since that would use test data. December also did the early stopping, so it is not a fully held-out calibration set, and the conformal guarantee assumes December and Jan-Feb behave alike, which they need not.

## Bottleneck sections
- persistence = share of days on which the section's mean added delay is above zero.
- Observations into a run's last stop are excluded (they mix arrival and departure delay).
- Sections need at least 30 days: 28,497 of 29,146 qualify. 15,392 add delay on more than half of their days: 14,347 not flagged and 1,045 flagged.
- KMeans on persistence, mean added minutes, day-to-day spread and observations per day. k = 5 has the best silhouette (0.297), which is weak structure: treat the clusters as a rough grouping.
- Descriptive over the whole year. It is not a forecast and says nothing about causes.

**Artefacts.** 1,066 ranked sections are flagged `likely timetable artefact` and ranked separately, including 18 of the 20 that would otherwise top the list. See "Are the top bottlenecks real?" in [DATA.md](DATA.md). The clusters are still computed over all ranked sections.

## Service

```
.venv/bin/uvicorn ml.serve:app --port 8000
```

`POST /predict` with `train_no`, `run_date`, `observed` (stop number and delay for stops passed) and an optional `target_station_no`. `GET /trains/{train_no}/stops` lists the route.
