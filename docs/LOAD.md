# Monitoring and load test

Scraped third-party public data, not official CRIS/NTES/RTIS data.

## Monitoring
Micrometer exposes `/actuator/prometheus` on the API inside the compose network only (the port is not published, and nginx forwards `/api/` alone). Prometheus scrapes it every 5 s. Grafana (http://localhost:3000, user `admin`, password `GRAFANA_PASSWORD`) opens on the provisioned **SectionPulse API** dashboard: request rate, p95 latency, errors, forecasts by source (model or fallback), logins by outcome, database connections, heap and CPU.

## Load test
    .venv/bin/python -m scripts.load_test     # stack must be up; USERS=50 HOLD=2m by default

k6 goes through nginx with a mix of 25% ranking, 25% section series, 20% train detail and 30% forecast, with 1 s think time. It logs in once; login (BCrypt) is not part of the measurement. Figures are from `reports/load_metrics.json`.

**50 virtual users: p95 2,821 ms** over all requests (median 1,030 ms), 3,265 requests at 21.6 per second, none failed, no forecast fell back.

| Endpoint | Median (ms) | p95 (ms) |
|---|---|---|
| ranking | 1,660 | 3,005 |
| section series | 809 | 2,519 |
| train detail | 1,439 | 3,066 |
| forecast | 310 | 1,398 |

**This is slow, and it is not fixed.** In the sample taken during the run, Oracle used 171% of a CPU thread while the API used 12%. Oracle Free is limited to 2 CPU threads, and a train detail request that takes a few milliseconds on an idle stack takes seconds here, so requests are most likely waiting on the database, led by the ranking query. Caching the ranking is the obvious next step and has not been tried. The load generator and the whole stack shared one laptop.
