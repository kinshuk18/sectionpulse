# SectionPulse

Finds where trains lose time between stations, which sections are chronic bottlenecks, and predicts downstream delay with a P50/P90 range.

Related use case: the CRIS Centre of Excellence "mid-section detention of trains". SectionPulse is a station-to-station version built on public data.

## Data disclaimer

- The data is scraped third-party public data (etrain.info, via a Kaggle dataset). It is **not** official CRIS, NTES or RTIS data.
- The data has no cause field, so this project makes no claims about why delays happen.
- Every number in this README comes from a script in this repo.
- No synthetic data appears in results. The raw dataset is not committed because no licence is stated.

## Status

Phase 1: data checks and PySpark ETL are built. ML, Oracle, API, web and infra are not built yet.

Data findings and ETL counts: [docs/DATA.md](docs/DATA.md).

## Run the ETL

Needs Java 17, 21 or 25, Python 3.11+, the four dataset CSVs and `stations.json` (from datameet/railways) in `data/raw/`.

    python3 -m venv .venv
    .venv/bin/pip install -r etl/requirements.txt
    .venv/bin/python -m pytest etl/tests
    .venv/bin/python -m etl.pipeline
