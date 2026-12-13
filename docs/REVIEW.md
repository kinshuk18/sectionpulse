# Phase 7 review (13 Dec 2026)

A fresh review of leakage, claims and security, assuming nothing earlier was correct. **Blocking** findings were fixed in this review. **Open** findings are known and not fixed.

## 1. Leakage

Evidence from the code:

| Check | Where | Result |
|---|---|---|
| Time split by run start date: train before 2025-12-01, validation December 2025, test from 2026-01-01 | `ml/build_dataset.py` `TRAIN_END`, `TEST_START`, `split_column` | correct |
| History for a run in month m uses only dates before m; validation and test use history frozen at 2025-11-30 | `history_by_month`: `cutoff = min(m, train_end)`, `history()` filters `date < before` | correct, tested (`test_history_never_includes_own_or_later_month`) |
| Lag features are earlier stops of the same run only | `add_context`: `station_no + 1`, `+ 3` joined onto `seq_cur`; origin is stop 1 | correct |
| Early stopping uses December only | `ml/train.py` `train_variant`: `valid_sets=[dva]` (December) | correct |
| P90 shift fitted on December only | `train_variant`: `conformal_shift(y_va, p90_va)` runs before test is loaded | correct |
| Suspect-reading rule uses no test result and no model error | `ml/artefacts.py` `suspect_readings`: reads only the run's own delays and the timetable; it has no threshold to tune | correct, tested (`test_suspect_reading_*`) |
| Served history | `serving_history` built with `history(usable, TRAIN_END)` | correct |

Open:
- **The clean-test filter uses information from after the prediction** (the target reading and the next stop). It is an evaluation lens only; a live system could not know which forecasts are "clean". Stated in README and ML.md.
- The route length (`n_stops`) is taken from the whole year, test included. Treated as timetable knowledge; a timetable change in Jan-Feb would leak slightly.
- December does both early stopping and calibration, so the calibration set is not fully held out.
- The bottleneck flag thresholds (`ml/artefacts.py`) were chosen after looking at the whole-year top 20. They affect the ranking, not the forecast.

## 2. Claims

`scripts/check_doc_numbers.py` (new) checks that every number in a Markdown file appears in `reports/*.json`. It runs in CI for README.md (`scripts/tests/test_docs_numbers.py`). The headline figures are also paired with their exact report keys.

Blocking (fixed):
- **Reports and docs were out of step with the code.** The working tree trained a new "clean" model, but `reports/ml_metrics.json`, README, ML.md and the UI described the earlier model. Retrained (`python -m ml.train`, 10:48) and every figure rewritten from the new report.
- **CI would have failed.** The old `test_docs_numbers.py` read report keys the new `ml_metrics.json` no longer has. Rewritten.
- **The served model is not more accurate, and the docs now say so.** 16.27 min on all test examples against 15.90 for the model trained on all readings; 15.56 against 15.54 on clean ones.
- **UI hard-coded "89.7%"** P90 coverage; the served model gives 89.6% (`web/src/app/train-lookup.ts`).
- **"569 MB" in DATA.md was in no report.** Replaced by a pointer to `output_bytes`. A derived figure ("525,600 minutes") was reworded.
- **Load test p95 was out of date** (2,821 ms, before the ranking cache). Re-measured by the latency work: 2,526.4 ms before and 26.6 ms after the cache, at 50 users. README states that the test repeats one ranking filter, so the cache almost always hits.
- **Credible and flagged bottleneck counts were not separable.** `ml/bottlenecks.py` now writes `not_flagged_adding_delay_on_most_days` (14,347) and `flagged_adding_delay_on_most_days` (1,045). The rerun changed nothing else beyond float rounding in the last digit.

Checked, no problem found: no cause claims, no claim of official data, every built feature exists (Oracle package, JWT roles, Grafana, k6, CI), README and UI footer carry the data disclaimer.

Open:
- The checker proves a figure exists in some report, not that it sits next to the right label; only headline figures are paired by key.
- Ports, HTTP codes, timeouts and versions in docs/API.md and docs/LOAD.md are configuration, not measurements, and are not in reports.
- No public web page for the CRIS Centre of Excellence use case was found, so the README names it without a link.

## 3. Security

Checked, no problem found:
- **Secrets:** `git log --all` has no `.env`, data, model or key file; no password, secret or token value in any diff. `.env` is gitignored. `scripts/check_tracked.py` runs in CI. CI uses throwaway `ci-only-*` database passwords.
- **Roles on each endpoint** (`SecurityConfig`): login public; `/api/admin/**` CONTROLLER only; every other `/api/**` VIEWER or CONTROLLER; anything else denied. REST Assured tests: no token 401, bad or expired token 401, VIEWER refresh 403, CONTROLLER refresh 204.
- **Rate limit:** 5 failed logins per client per 60 s, then 429 (`LoginRateLimiter`, `LoginRateLimitIT`).
- **CORS:** none configured, so browsers block cross-origin calls; the UI is same-origin behind nginx.
- **Default passwords:** compose refuses to start without each password (`:?set in .env`). The API refuses `change-me*` values, passwords under 12 characters and JWT secrets under 32 bytes. Ports bind to 127.0.0.1 only.

Open:
- No TLS; no token revocation (15-minute tokens).
- `/actuator/prometheus` and Swagger UI are open in `SecurityConfig`; this relies on the API port not being published (nginx forwards `/api/` only).
- The login limit is in memory and per address, so guessing spread over many addresses is not stopped.
- The token is kept in `sessionStorage`, which any injected script can read.

## 4. Other open items
- Load: the 26.6 ms p95 flatters real use (one repeated filter; cache and pool change not measured apart; one laptop).
- Screenshots were retaken with the served model (blocking item above, fixed).
- The P50 model reached 1,497 of 1,500 rounds.
- P90 coverage is under 90% on test, and only one winter period was tested.
