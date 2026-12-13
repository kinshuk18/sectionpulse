# SectionPulse

**Where trains lose time, and how late they may be.** A tool for railway operations and planning in India, built on public data.

**Live demo (read-only, works on a phone): https://kinshuk18.github.io/sectionpulse/**

![SectionPulse home page with the three headline figures](docs/img/home-desktop.png)

## In plain words

Trains often lose time on the stretch between two stations, and some stretches do so day after day. SectionPulse reads a year of public train-running records for India and ranks those stretches by how much time they lose, on a map. It sets aside stretches whose figures look like errors in the source data. For a train already on its way, it also estimates how late it will be at later stations: a likely figure and an upper figure. Both are checked against simple rules on months the model never saw. It is a demonstration on public data, not an operational tool.

**Data disclaimer.** The records were scraped from etrain.info by a third party and published on Kaggle. They are **not** official NTES or RTIS data and have not been checked against them. They hold no reason for any delay, so nothing here says what causes delay.

## Headline results

Every figure is read from `reports/*.json`, written by the scripts in this repo; `python3 -m scripts.check_doc_numbers --all` checks README, docs and the web app against them.

**Delay forecast against two simple rules.** Trained on February to November 2025, tuned on December 2025, scored once on 1 January to 7 February 2026. Error is the average gap in minutes between forecast and reported delay; lower is better.

| Test predictions | Count | SectionPulse | "Delay stays the same" | "Usual delay at that station" | Within the upper figure (target 90%) |
|---|---|---|---|---|---|
| all | 363,351 | **16.27** | 22.93 | 28.28 | 89.65% |
| clean (no suspect reading used) | 328,336 | **15.56** | 22.15 | 27.97 | 89.73% |

| Other results | Figure |
|---|---|
| Station records analysed (after cleaning) | 36,539,359 of 38,428,703 |
| Stretches ranked (at least 30 days of data) | 28,497 |
| **credible (not flagged)** | **27,431**, of which 14,347 add delay on more than half of their days |
| **flagged as likely source-data errors** | **1,066**, of which 1,045 add delay on more than half of their days |
| API response time, p95, laptop | 26.6 ms with 50 simulated users (ranking cached; 2,526.4 ms without the cache) |

- The forecast beats both simple rules on both rows. The upper figure falls just short of its 90% target.
- A **suspect reading** is a reported delay that would mean the train left a station before it left the previous one. The "clean" row leaves out predictions that use one. It is a check on the evaluation only: in live use nobody knows in advance which readings will turn out suspect.
- Leaving suspect readings out of training did not make the forecast more accurate: a model trained on all readings scores 15.90 on all predictions and 15.54 on clean ones ([docs/ML.md](docs/ML.md)).
- A stretch is flagged when most of its added minutes sit next to a suspect reading, or when it adds nearly the same large amount every day. Flagged stretches are never mixed into the main ranking. Not flagged does not mean proven ([docs/DATA.md](docs/DATA.md#are-the-top-bottlenecks-real)).

## How this differs from existing tools

- **Passenger ETA apps** forecast one train's arrival for one traveller.
- **Research papers** forecast train or station delays, for example a graph network for the average delay at Indian stations (Chowdhury et al., RSTGCN, `arXiv:2510.01262`) and Markov and regression models for train delays at stations (Gaurav and Srivastava, `arXiv:1806.02825`).
- **SectionPulse** ranks the stretches between stations by persistent lost time, flags stretches and readings that look like faults in the source data instead of ranking them, and gives a likely figure and an upper figure that are checked against two simple baselines on held-out months.

## How it is built

```mermaid
flowchart LR
  K[Kaggle CSV files<br/>scraped from etrain.info] --> E[PySpark ETL<br/>clean, order stops,<br/>delay added per stretch]
  S[datameet station<br/>coordinates] --> E
  E --> P[(Parquet)]
  P --> M[LightGBM P50 / P90<br/>+ stretch ranking]
  M --> F[FastAPI model service]
  P --> O[(Oracle Database Free<br/>partitioned tables,<br/>PL/SQL ranking package)]
  O --> A[Spring Boot API<br/>JWT roles VIEWER / CONTROLLER]
  F --> A
  A --> W[Angular + Leaflet UI]
  A --> PR[Prometheus] --> G[Grafana]
  P --> X[Snapshot export] --> D[GitHub Pages demo<br/>Angular, no server]
  CI[GitHub Actions CI<br/>Python, JUnit + REST Assured,<br/>Angular tests, number check] -.-> A
```

**Tech stack.** PySpark and Parquet (ETL); LightGBM quantile models and FastAPI (forecast); Oracle Database Free with a range-partitioned fact table, a materialized view and a PL/SQL package (storage and ranking); Java with Spring Boot, Spring Data JPA, Spring Security and JWT (API); Angular and Leaflet (UI); Micrometer, Prometheus and Grafana (monitoring); k6 (load test); JUnit, REST Assured, Vitest, pytest and Playwright (tests); Docker Compose and GitHub Actions (run and CI); GitHub Pages (demo). Versions: [docs/DATA.md](docs/DATA.md), [docs/API.md](docs/API.md).

![Map of stretches, coloured by minutes lost per train](docs/img/map-desktop.png)

![Train forecast: likely delay, upper figure and simple guess, against what happened](docs/img/forecast-desktop.png)

Phone-width screenshots are in [docs/img](docs/img), from `scripts/ui_review.py`, which also checks for console errors, failed requests, broken links and text running off the page.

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

## More results: where the lost time sits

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

One-page explanation: [docs/HANDOUT.md](docs/HANDOUT.md). Short demonstration: [docs/DEMO.md](docs/DEMO.md). Review findings, each marked fixed or open: [docs/REVIEW.md](docs/REVIEW.md).

## Limitations

- **No cause data.** The source does not say why a train was late, so SectionPulse ranks where time is lost, never why.
- **Arrival or departure is inferred.** The source does not say which it records. This project reads it as departure delay, because 41.6% of values at the last stop are negative against 0.055% at stops in between. That cannot be fully proven ([evidence](docs/DATA.md#delay-unit-and-arrival-or-departure-both-inferred)).
- **Suspect readings.** Some stations report a delay that contradicts their neighbours. They are flagged, never edited. The forecast is scored against the source's figures, not against where the train really was.
- **Upper-figure coverage is just under 90%** on the test period, and only one winter period of about five weeks was tested.
- **Response time (p95) is a laptop figure, and a flattering one.** With 50 simulated users, 95% of requests finished within 26.6 ms once the ranking was kept in memory for 60 seconds, against 2,526.4 ms without it. The test always asked for the same ranking, so it almost never had to go back to the database; real users with varied filters would see slower answers. A database connection change was made at the same time and not measured separately ([docs/LOAD.md](docs/LOAD.md)).
- **Sort orders in the full app.** The PL/SQL ranking returns the top 500 by share of days, so in the full app "Total hours lost" and "Minutes lost per train" re-sort those 500. The public demo holds the true top for each order ([docs/REVIEW.md](docs/REVIEW.md)).
- **No TLS.** Everything runs over plain HTTP, for local use only. Tokens cannot be revoked before they expire.
- **Missing map points.** 870 stations have no coordinates in the old station file and are not drawn.

## With live locomotive GPS data (such as RTIS)

- **Frequent position reports instead of one reading per station.** Time lost could be placed inside a stretch, between stations. Today a stop at a signal and slow running look the same.
- **Official timetable and running data.** The suspect-reading flags exist only because the scraped figures contradict each other. Official data would remove most of that doubt, and the arrival-or-departure question would not arise.
- **Live forecasts.** The forecast could update as each position arrives, rather than at the last station passed.
- **Causes, if paired with control-office records.** Only with a cause field could the tool begin to say why time is lost; RTIS position data alone would still not say that.
- **Real scale and security.** National live data would need proper load testing on server hardware, TLS, token revocation and audit logs.
