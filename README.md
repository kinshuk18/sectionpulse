# SectionPulse

**Live demo (read-only, works on a phone): https://kinshuk18.github.io/sectionpulse/**

The demo is a fixed snapshot of this project's outputs, with no login and no server. The full system (Oracle database, secured API, monitoring) runs with `docker compose` (see [How to run it](#how-to-run-it)).

![Public demo: home page](docs/img/home-desktop.png)

## In plain words

Trains often lose time between two stations, and some stretches of line cause trouble day after day. SectionPulse uses a year of public train-running records to find those stretches and show them on a map of India, ranked by how often they add delay. For a train already on its way, it also estimates how late it will be at a later station: a likely figure, and a figure it should stay within on nine days out of ten.

The Centre of Excellence at CRIS has listed a use case called "mid-section detention of trains". SectionPulse is a small version of that idea, built only on public data, working station to station. It is a demonstration of method, not an operational tool.

## Data disclaimer

The data is public, scraped from etrain.info by a third party and published on Kaggle.
It is **not** official CRIS, NTES or RTIS data, and it has not been checked against them.
It has no record of why a train was late, so nothing here says what causes delay.

## Results

Every figure below is read from `reports/*.json`, written by the scripts in this repo; `python3 -m scripts.check_doc_numbers` checks that each one is there.

### Delay forecast against simple rules

Trained on February to November 2025, tuned on December 2025, and scored once on January to February 2026, which the model never saw. Error is the average gap in minutes between forecast and reported delay; lower is better.

| Test predictions | Count | SectionPulse | "Delay stays the same" | "Usual delay at that station" | Within the upper figure (target 90%) |
|---|---|---|---|---|---|
| all | 363,351 | **16.27** | 22.93 | 28.28 | 89.6% |
| clean (no suspect reading used) | 328,336 | **15.56** | 22.15 | 27.97 | 89.7% |

- On both rows the forecast beats both simple rules.
- A **suspect reading** is a reported delay that would mean the train left a station before it left the previous one. The "clean" row leaves out predictions that use such a reading at either end. This is a check on the evaluation only: in live use nobody knows in advance which readings will turn out suspect.
- The upper figure falls just short of its 90% target.
- Leaving suspect readings out of training did not make the forecast more accurate. A model trained on all readings scores 15.90 on all predictions and 15.54 on clean ones. The served model is the one trained without suspect readings; both are in `reports/ml_metrics.json` ("clean" and "previous"). Details: [docs/ML.md](docs/ML.md).

### Stretches that lose time

| Stretches between two stops with at least 30 days of data | Count |
|---|---|
| ranked | 28,497 |
| **not flagged** | **27,431** |
| of which add delay on more than half of their days | 14,347 |
| **flagged as likely errors in the source data** | **1,066** |
| of which add delay on more than half of their days | 1,045 |

A stretch is flagged when most of its added minutes sit next to a suspect reading, or when it adds nearly the same large amount every day. Flagged stretches are listed separately and never mixed into the main ranking. Not flagged does not mean proven. Evidence: [docs/DATA.md](docs/DATA.md#are-the-top-bottlenecks-real).

## Summaries for a quick look

Only sections not flagged as suspect are counted here (27,431 of them). "Added minutes" means delay added on a section, summed over every train run, less any time made up. Every figure is from `reports/officer_views.json` (`python -m ml.officer_views`).

**Lost time is spread widely.** The top 10 sections hold 1.6% of all added minutes (48,537 train runs) and the top 20 hold 2.8% (134,160 train runs). It takes 2,000 sections to reach half, out of 17,112 that add delay on balance.

| Top sections by added minutes | Minutes per train | Train runs |
|---|---|---|
| KHARAGPUR JN → SANTRAGACHI JN | 40.7 | 5,743 |
| CHAKRADHARPUR → TATANAGAR JN | 76.6 | 2,648 |
| NEW DELHI → KANPUR CENTRAL | 31.6 | 5,068 |

**Months (pattern, not cause).** Across the top 10 sections, trains lost the most time on average in December 2025 (45.3 min), February 2025 (35.6 min) and February 2026 (35.1 min), and the least in April 2025 (19.8 min). The two Februaries are part months, and there is only one year of data.

**Zones (a partial view).** Zones come from `stations.json`, which gives none for many stations. Only 45.4% of stations match, so 9,772 sections are placed and 17,659 are left out. The placed ones hold 26.5% of added minutes, and only 1 of the top 20 sections is among them.

| Zone | Added minutes (placed sections only) | Sections placed |
|---|---|---|
| NR | 3,990,108 | 1,487 |
| WR | 2,041,733 | 947 |
| SWR | 2,011,105 | 821 |

**Section card.** Selecting a section shows one sentence (average minutes lost, share of days, trains observed) and a day-by-day chart. There is no card under 90 days or 100 train runs: 26,228 sections have one and 1,203 do not.

![Summary page](docs/img/summary-desktop.png)

For a one-page explanation see [docs/HANDOUT.md](docs/HANDOUT.md); for a short demonstration, [docs/DEMO.md](docs/DEMO.md).

## How it is built

```mermaid
flowchart LR
  K[Kaggle CSV files<br/>scraped from etrain.info] --> E[PySpark ETL<br/>clean, order stops,<br/>delay added per section]
  S[datameet station<br/>coordinates] --> E
  E --> P[(Parquet files)]
  P --> M[LightGBM P50 / P90<br/>forecast + bottleneck ranking]
  P --> L[Loader]
  L --> O[(Oracle Database Free<br/>partitioned tables,<br/>PL/SQL ranking package)]
  M --> F[FastAPI model service]
  O --> A[Spring Boot API<br/>JWT roles VIEWER / CONTROLLER]
  F --> A
  A --> W[Angular + Leaflet UI<br/>behind nginx]
  A --> PR[Prometheus] --> G[Grafana]
```

## Screenshots

![Map of stretches, coloured by minutes lost per train](docs/img/map-desktop.png)

![Train forecast: likely delay and how high it could be, against what happened](docs/img/forecast-desktop.png)

Phone-width screenshots are in [docs/img](docs/img). They come from `scripts/ui_review.py`, which also checks for console errors, failed requests and text running off the page.

## How to run it

The raw dataset is not redistributed, because no licence is stated: download it yourself from Kaggle. This repository holds code and results (`reports/*.json`, query plans, screenshots) and the demo snapshot in `web/public/demo/`. The snapshot is aggregates plus one small excerpt: the reported delays of a random sample of test-period runs, shown beside the model's forecasts. It holds no full dataset, processed data or trained models. It is rebuilt with `.venv/bin/python -m scripts.export_demo`.

Needs Docker, Python, Java (versions in [docs/DATA.md](docs/DATA.md) and [docs/API.md](docs/API.md)), the four Kaggle CSV files and `stations.json` from datameet/railways in `data/raw/`, and a `.env` copied from `.env.example` with your own passwords.

Build the data and models once (do not run this while the Docker stack is up):

```
python3 -m venv .venv
.venv/bin/pip install -r etl/requirements.txt -r ml/requirements.txt
.venv/bin/python -m etl.pipeline
.venv/bin/python -m ml.build_dataset
.venv/bin/python -m ml.train
.venv/bin/python -m ml.bottlenecks
.venv/bin/python -m ml.officer_views
```

Start everything:

```
docker compose up -d --build
```

The UI is at `http://localhost:4200` and Grafana at `http://localhost:3000`. After rebuilding the data: `docker compose run --rm -e FORCE_RELOAD=1 loader`. Component guides: [docs/DATA.md](docs/DATA.md), [docs/ML.md](docs/ML.md), [docs/DB.md](docs/DB.md), [docs/API.md](docs/API.md), [docs/LOAD.md](docs/LOAD.md), [web/README.md](web/README.md). Review findings: [docs/REVIEW.md](docs/REVIEW.md).

## Limitations

- **No cause data.** The source does not say why a train was late, so SectionPulse ranks where time is lost, never why.
- **Arrival or departure is inferred.** The source does not say which it records. This project reads it as departure delay, because 41.6% of values at the last stop are negative against 0.055% at stops in between. That cannot be fully proven ([evidence](docs/DATA.md#delay-unit-and-arrival-or-departure-both-inferred)).
- **Suspect readings.** Some stations report a delay that contradicts their neighbours. They are flagged, never edited. The forecast is scored against the source's figures, not against where the train really was.
- **Upper-figure coverage is just under 90%** on the test period, and only one winter period of about five weeks was tested.
- **Response time (p95) is a laptop figure, and a flattering one.** With 50 simulated users, 95% of requests finished within 26.6 ms once the ranking was kept in memory for 60 seconds, against 2,526.4 ms without it. The test always asked for the same ranking, so it almost never had to go back to the database; real users with varied filters would see slower answers. A database connection change was made at the same time and not measured separately ([docs/LOAD.md](docs/LOAD.md)).
- **No TLS.** Everything runs over plain HTTP, for local use only. Tokens cannot be revoked before they expire.
- **Missing map points.** 870 stations have no coordinates in the old station file and are not drawn.

## With RTIS data, this would change as follows

- **Frequent position reports instead of one reading per station.** Time lost could be placed inside a stretch, between stations, which is what "mid-section detention" means. Today a stop at a signal and slow running look the same.
- **Official timetable and running data.** The suspect-reading flags exist only because the scraped figures contradict each other. Official data would remove most of that doubt, and the arrival-or-departure question would not arise.
- **Live forecasts.** The forecast could update as each position arrives, rather than at the last station passed.
- **Causes, if paired with control-office records.** Only with a cause field could the tool begin to say why time is lost; RTIS position data alone would still not say that.
- **Real scale and security.** National live data would need proper load testing on server hardware, TLS, token revocation and audit logs.
