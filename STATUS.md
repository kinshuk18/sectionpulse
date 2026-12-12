# STATUS (Phases 0-6 done; 2026-12-13 overnight run, parts A-F)

## Done
- A: nothing from data/, models/, .env, target/, dist/, node_modules/ is tracked or in history. Public repo.
  Derived data WAS pushed: aggregate reports (station codes, delay statistics), query plans, UI screenshots. No raw rows, Parquet, models or secrets.
- B: 18 of the raw top 20 sections are source artefacts; 1,066 flagged and ranked separately. No ETL bug. docs/DATA.md.
- C: P90 test coverage 86.2% -> 89.7% (shift fitted on December only). Still under 90%.
- D: arrival/departure stated as inferred, with evidence. E: 5 failed logins/min, 15-min JWT, tests.
- F: `docker compose up -d --build`, Prometheus, Grafana, k6, CI (green on GitHub).

## Broken / limits
- Load: 50 users, p95 2,821 ms at 21.6 req/s, 0 failed. Slow; likely Oracle Free's 2-CPU limit. Not fixed.
- Forecast trains on the same suspect readings (near-zero between late neighbours).
- No TLS or token revocation. 870 stations without coordinates.

## Decisions
- "Very low variance" (std <= 0.25 x mean) caught only 40 sections, so added a clock rule: time going backwards.
- Source values are flagged, never edited. CPK-NHLG and JAJ-PNBE pass both rules; not proven real.
- One conformal shift, not per horizon. Login limit is per IP, in memory. API and metrics ports not published.
- Added a random GRAFANA_PASSWORD to local .env.

## Run
- Stack is stopped: docker compose up -d (UI :4200, Grafana :3000). Never run Spark while it is up.
- Data rebuild: etl.pipeline, ml.build_dataset, ml.train, ml.bottlenecks, then FORCE_RELOAD (README).

## Next
- Phase 7 review (leakage, security, claims); README diagram, CRIS link and "with RTIS data" section.
- Cache the ranking and re-run the load test. Resume bullets from reports/.
