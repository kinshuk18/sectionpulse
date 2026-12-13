# Monitoring and load test

Scraped third-party public data, not official CRIS/NTES/RTIS data.

## Monitoring
Micrometer exposes `/actuator/prometheus` on the API inside the compose network only (the port is not published, and nginx forwards `/api/` alone). Prometheus scrapes it every 5 s. Grafana (http://localhost:3000, user `admin`, password `GRAFANA_PASSWORD`) opens on the provisioned **SectionPulse API** dashboard: request rate, p95 latency, errors, forecasts by source (model or fallback), logins by outcome, database connections, heap and CPU.

Timers added for profiling: `sectionpulse.ranking.db` (the whole database side of a ranking), `sectionpulse.model.call`, `sectionpulse.serialize` (JSON writing, per endpoint) and the Caffeine `cache_*` metrics for the ranking cache. Spring Data repository and Hikari pool timers come with Spring Boot.

## Load test
    .venv/bin/python -m scripts.load_test before    # or: after; the stack must be up; USERS=50 HOLD=2m by default

k6 goes through nginx with a mix of 25% ranking, 25% section series, 20% train detail and 30% forecast, with 1 s think time. It logs in once; login (BCrypt) is not part of the measurement. While k6 runs, `scripts/profile_api.py` reads the API timers, Oracle's `v$sql` for the application's statements, and samples `v$session` twice a second. All figures are from `reports/load_metrics.json`. The load generator and the whole stack share one laptop (12 threads, 15 GB).

## Result: 50 virtual users, same script and duration

| | earlier run | before | after |
|---|---|---|---|
| p95 (ms) | 2,820.7 | 2,526.4 | **26.6** |
| p99 (ms) | 3,794.6 | 3,078.2 | 36.0 |
| median (ms) | 1,030.3 | 448.0 | 11.8 |
| requests per second | 21.6 | 24.8 | 44.1 |
| failed requests | 0 | 0 | 0 |
| forecasts that fell back | 0 | 0 | 1 |

`earlier run` is the Phase 6 measurement. `before` is the same code plus the timers above, measured again today as the baseline. `after` has the fixes below.

| p95 by endpoint (ms) | before | after |
|---|---|---|
| ranking | 2,637.5 | 10.2 |
| section series | 2,123.5 | 25.1 |
| train detail | 2,950.1 | 25.9 |
| forecast | 1,430.2 | 30.4 |

## Where the time went (before)

| Step | Mean per call |
|---|---|
| ranking, whole database side | 1,239.6 ms |
| ranking SQL inside Oracle (elapsed / CPU) | 730.5 / 303.4 ms, 110,769 buffer gets |
| waiting for a pool connection (all requests) | 297.7 ms |
| train route query inside Oracle | 0.6 ms |
| route read as the API saw it (mostly waiting) | 361.7 ms |
| model service call | 13.7 ms |
| JSON serialisation | under 1 ms on every endpoint |

Oracle had 4.2 active application sessions on average. 51% of samples were on CPU and 48% waited on `resmgr:cpu quantum`: Oracle Free caps itself at 2 CPU threads, and its CPU sample was 185%. The ranking aggregated the whole year on every request (918 times in the run). Every other request then waited for a connection held by a ranking. The model service and serialisation were never the problem.

The live plan of the ranking (`db/plans/ranking_package_under_load.txt`) reads all 362K rows of `mv_section_month` with a full scan. That is required, because a whole-year ranking aggregates every month row, and no index removes it. The cost comes from a misestimate: Oracle expects 1 group after `HAVING` instead of about 28,000, and does two nested-loop index lookups per group. The SQL was not changed.

## Fixes
1. **Ranking cache** (`RankingService`, Caffeine): one entry per filter (months, minimum days, zone, flagged), 60 s TTL (`RANKING_CACHE_TTL_SECONDS`), at most 200 filters. Concurrent misses for one filter wait for a single database call. A failed read is not cached. `POST /api/admin/refresh` clears it. After a reload from outside the API, a ranking up to 60 s old can be served.
2. **Pagination**: the cache holds up to 500 rows per filter, and `limit` and `page` cut a page from it (`X-Total-Count` header). The default response is unchanged (first 50 rows).
3. **Hikari pool 10 → 4** (`DB_POOL_SIZE`), connection timeout 30 s → 3 s. With 2 Oracle CPU threads, more sessions only queue inside Oracle.
4. **Model timeout**: connect 500 → 200 ms, read 1,500 → 500 ms. The service answers in about 10 to 14 ms under this load. One forecast in the after run took longer and got the labelled fallback.
5. No index or materialized view change: the series and route queries already use index range or unique scans, and the ranking scan is explained above.

After: 3 ranking reads reached Oracle during the run, the mean pool wait was 0.01 ms, Oracle's CPU sample was 12%, and all samples of active sessions were on CPU.

## Limits of this result
- **The cache is doing most of the work, and the test favours it.** k6 always asks for the same ranking filter, so the cache missed only 3 times. Users with many different filters would miss more, and each miss still costs about 0.2 to 1.2 s of database time.
- The cache, pool and timeout changes were made together and not measured separately.
- One laptop ran both the load and the stack. With 1 s think time, 50 users cannot send more than about 50 requests a second, so 44.1 req/s is close to what this script can generate, not a server limit.
- Two runs of 2 minutes each; run-to-run spread was not measured (`earlier run` and `before` differ by about 300 ms at p95 on near-identical code).
