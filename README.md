# SectionPulse

Finds where trains lose time between stations, which sections are chronic bottlenecks, and predicts downstream delay with a P50/P90 range.

Related use case: the CRIS Centre of Excellence "mid-section detention of trains". SectionPulse is a station-to-station version built on public data.

## Data disclaimer

- The data is scraped third-party public data (etrain.info, via a Kaggle dataset). It is **not** official CRIS, NTES or RTIS data.
- The data has no cause field, so this project makes no claims about why delays happen.
- Every number in this README comes from a script in this repo.
- No synthetic data appears in results. The raw dataset is not committed because no licence is stated.

## Status

Built: data checks, PySpark ETL, delay forecasting and bottleneck ranking with a FastAPI service, an Oracle schema with a PL/SQL package, a JWT-secured Spring Boot API and an Angular + Leaflet UI. Monitoring, load testing and CI are not built.

- Data findings and ETL counts: [docs/DATA.md](docs/DATA.md)
- Model results, baselines and limits: [docs/ML.md](docs/ML.md)
- Oracle schema and tuning: [docs/DB.md](docs/DB.md)
- API: [docs/API.md](docs/API.md)
- Web UI: [web/README.md](web/README.md)

On the Jan-Feb 2026 test sample the P50 forecast has a mean absolute error of 15.90 min, against 22.93 min for "current delay carries forward" and 28.07 min for the historical median. P90 coverage is 86.2% uncalibrated and 89.7% after a shift fitted on December only, still just under its 90% target (`reports/ml_metrics.json`).

## Limitations
- **Arrival or departure delay is inferred, not documented.** The source does not say which it records. This project reads it as departure delay before the last stop and arrival delay at it, because 41.6% of last-stop values are negative against 0.055% at intermediate stops. Arrival delay with early values floored to 0 cannot be ruled out ([evidence](docs/DATA.md#delay-unit-and-arrival-or-departure-both-inferred)).
- **Some source readings are wrong.** Many sections that looked like the worst bottlenecks come from a station reporting near-zero delay between late neighbours. They are flagged `likely timetable artefact` and ranked separately ([evidence](docs/DATA.md#are-the-top-bottlenecks-real)). Unflagged does not mean proven. The forecast is trained and scored on the same readings.
- P90 is slightly under its 90% target on test, and only one winter test period was used.
- **Not done: TLS.** Everything runs over plain HTTP, for local use only.
- **Not done: token revocation.** A JWT stays valid until it expires (15 minutes); signing out only discards it in the browser.
- The login rate limit is per client address and in memory.
- 870 stations have no coordinates and are not drawn; the coordinate file is old and not independently checked.

## Screenshots

![Bottleneck map and ranked sections](docs/img/bottlenecks.png)

![Train forecast with P50 and P90](docs/img/forecast.png)

## Run the ETL

Needs Java 17, 21 or 25, Python 3.11+, the four dataset CSVs and `stations.json` (from datameet/railways) in `data/raw/`.

    python3 -m venv .venv
    .venv/bin/pip install -r etl/requirements.txt
    .venv/bin/python -m pytest etl/tests
    .venv/bin/python -m etl.pipeline

## Train and serve

    .venv/bin/pip install -r ml/requirements.txt
    .venv/bin/python -m ml.build_dataset
    .venv/bin/python -m ml.train
    .venv/bin/python -m ml.bottlenecks
    .venv/bin/uvicorn ml.serve:app --port 8000
