# Independent review (final, 13 Dec 2026)

Final pass (13 Dec, afternoon): forecast default run and the "2,000 stretches reach half" figure re-verified from full data (`scripts/check_half.py`); sort order moved into the PL/SQL package; compose refuses placeholder passwords; all tests, the number check, the live role check and the UI review (local and live, 1440 and 390 px) pass.

A sceptical second pass over leakage, figures and security, assuming the earlier review (Phase 7) could be wrong. Each finding is marked **fixed** (changed and re-tested in this pass or in Phase 7) or **open** (known, not fixed).

## 1. Leakage

Code evidence, re-read line by line:

| Check | Code | Result |
|---|---|---|
| Time split by run start date: train before 2025-12-01, validation December 2025, test from 2026-01-01 | `ml/build_dataset.py`: `TRAIN_END = date(2025, 12, 1)`, `TEST_START = date(2026, 1, 1)`, `split_column()` uses `date < TRAIN_END` then `date < TEST_START` | correct |
| History features (median and P90 per train and stop) use only the past | `history()` filters `date < before`; `history_by_month()` uses `cutoff = min(m, train_end)`, so a month never sees itself; validation and test use history frozen at `TRAIN_END` | correct; tested by `test_history_never_includes_own_or_later_month` |
| Lag features are earlier stops of the same run | `add_context()`: delays at `station_no + 1` and `station_no + 3` joined onto `seq_cur` (one and three stops back), origin is stop 1 | correct |
| Model fitted on train rows only | `ml/train.py` `train_variant()`: `lgb.Dataset(x_tr, …)`; `valid_sets=[dva]` is December | correct (December also stops boosting, see open item) |
| P90 calibrated on December only | `train_variant()`: `conformal_shift(y_va, p90_va)` runs before `load(data, "test", …)` is called; `ml/calibration.py` takes only the arrays it is given | correct |
| Global fallback median from train only | `build_dataset.py`: `global_median` filters `date < TRAIN_END` | correct |
| Suspect-reading rule never uses test results | `ml/artefacts.py` `suspect_readings()`: a hop that goes backwards in timetable time plus reported delay; reads only the run's own neighbouring readings and the timetable; no threshold, no model output, no metric | correct; tested (`test_suspect_reading_*`) |

Open:
- The "clean" test row selects predictions using readings from after the forecast (the target and the next stop). It is an evaluation lens only and is labelled so in README and ML.md.
- `n_stops` (route length) comes from the whole year, test included. It is timetable knowledge; a timetable change in Jan-Feb 2026 would leak slightly.
- December does both early stopping and calibration, so the calibration set is not fully held out.
- The bottleneck flag thresholds were chosen after looking at the whole-year top 20. They affect the ranking, not the forecast.

## 2. Figures

`python3 -m scripts.check_doc_numbers --all` now checks README, the docs, the words of every web page template and `web/public/headline.json` against `reports/*.json`. It passes.

- **Fixed: coverage was shown two ways.** The served model's test coverage is stored as 0.8965. README printed 89.6% (Python float formatting) and Phase 7 had changed the UI to match, while Angular's own rounding gives 89.7%; the checker accepted both. README, ML.md and the UI now show 89.65% (and 89.73% clean), and the paired test checks two decimals.
- **Fixed: figures typed into page templates.** The full app's forecast page had the test error and coverage written in by hand. Both builds now read `web/public/headline.json`, written from reports by `scripts/export_headline.py`; `--check` fails if it is stale.
- **Fixed: Map and Summary used different rankings.** Map ranked by share of days, Summary by total minutes. Both now use one shared order with a "Sort by" control (default total hours lost). The demo snapshot holds the top 500 for each order (1,248 stretches), so in the demo every order shows its true top. The API takes `sort=share|total|perTrain` and passes it to the PL/SQL package (`sort=bogus` is 400, tested in `ApiIT`).
- **Fixed (final pass): each order now has its true top 500 in the full app too.** `rank_sections` in `db/sql/03_package.sql` takes `p_order` (`share`, `total`, `perTrain`) and sorts before the 500-row cut; the API passes `sort` through and caches each order apart (`RankingService`). Tests: the PL/SQL block "sort order parameter" checks both orders are non-increasing over the whole year, that the top row by total is Kharagpur Jn → Santragachi Jn as in `reports/officer_views.json`, and that a bad order raises ORA-20005; `RankingServiceTest` and `ApiIT.sortOrderIsPassedToThePackageAndValidated` check the API side. Before this, with `sort=total` the full app showed Jharsuguda Jn → Rourkela first, because Kharagpur Jn → Santragachi Jn was outside the share-of-days top 500.
- **Fixed:** an indented code block in ML.md made a port number count as a figure; it is now fenced.
- Open: the checker proves a figure exists in some report, not that it sits beside the right label; only headline figures are paired by key (`scripts/tests/test_docs_numbers.py`).
- Open: API.md, LOAD.md and this file hold ports, HTTP codes and settings, not measurements, and are left out of `--all`.

## 3. Security

- Checked: roles on each endpoint (`SecurityConfig`): login public; `/api/admin/**` CONTROLLER only; other `/api/**` VIEWER or CONTROLLER; everything else denied.
- Checked live (this pass, `scripts/role_check.py` on the running compose stack): VIEWER signs in and sees the ranking, has no refresh button, and `POST /api/admin/refresh` with its token returns 403; CONTROLLER sees the button and the same call returns 204; no console errors in either session.
- Checked: login rate limit, 5 failed logins per client per 60 s, then 429 (`LoginRateLimiter`, `LoginRateLimitIT`).
- Checked: no secrets tracked (`scripts/check_tracked.py` passes; `.env` gitignored; CI uses throwaway passwords). Compose refuses to start without each password (`:?set in .env`); the API refuses `change-me*`, passwords under 12 characters and JWT secrets under 32 bytes.
- Fixed (final pass): Oracle and Grafana no longer start on the `change-me` placeholders. A compose service `env-check` exits 1 if any password or `JWT_SECRET` in `.env` starts with `change-me`, and both wait for it to succeed. Checked: with `.env.example` as the env file, `docker compose up -d grafana` stops with "service env-check didn't complete successfully: exit 1" and Grafana is never started; with a real `.env` it exits 0.
- Open: no general request rate limit (only failed logins); the login limit is in memory and per address.
- Open: no TLS, no token revocation (15-minute tokens), token in `sessionStorage`; `/actuator/prometheus` and Swagger are open and rely on the API port not being published.

## 4. Performance

- Latest real p95 in `reports/load_metrics.json` ("after"): 26.6 ms at 50 virtual users, against 2,526.4 ms before the ranking cache. Open: it flatters real use, because the test repeats one ranking filter on one laptop.

## 5. Other

- Fixed: employer-specific wording removed from tracked files. Open: older commits still contain it (`git log --all -S` with the removed name lists 11 commits; `--grep` lists none). History was not rewritten.
- Open: P90 coverage is under 90% on test, and only one winter period of about five weeks was tested.
