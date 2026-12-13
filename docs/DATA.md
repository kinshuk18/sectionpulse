# Data findings

Source: a Kaggle dataset scraped from etrain.info. It is **not** official CRIS, NTES or RTIS data, and it has no cause field.

Numbers below come from `scripts/profile_data.py` (`reports/data_profile.json`), `scripts/profile_route.py` (`reports/route_profile.json`) and `python -m etl.pipeline` (`reports/etl_metrics.json`).

## Files

| File | Rows | Columns | Nulls | Exact duplicates |
|---|---|---|---|---|
| combined_delay.csv | 38,428,703 | date, station_no, station_name, delay, train_no | delay: 1,874,271 | 0 |
| combined_schedule.csv | 172,112 | station_no, station_name, distance_from_origin, arrival_day, arrival_time, departure_day, departure_time, train_no | arrival_time, departure_time: 8,673 each | 0 |
| station_full_names.csv | 8,963 | station_name, station_full_name, station_zone, station_address | station_address: 94 | 0 |
| train_details.csv | 8,992 | train_no, train_name, type_code | none | 0 |

Types: `date` is `YYYY-MM-DD` (no bad values), `station_no` and `delay` are integers, `station_name` holds a station **code** (up to 4 characters), `train_no` is a digit string.

## Delay file

- Date range 2025-02-08 to 2026-02-07, 365 distinct dates. February 2025 and February 2026 are partial months.
- (`date`, `train_no`, `station_no`) is unique. So is (`date`, `train_no`, code).
- 1,895,758 runs across 7,033 trains. 34,317 runs have no delay value at all.

### station_no
- Position of the stop in the run. Every run starts at 1 and has no holes, so it gives stop order.
- Each (`train_no`, `station_no`) has one station code for the whole year.
- It does **not** line up with `station_no` in the schedule file: 6,714,008 rows have a different code at the same number, and 461,739 runs are longer than the schedule. Never join the two files on `station_no`; join on train and station code.

### Are neighbouring station_no values neighbouring stops?
Adjacent pairs in the delay file, checked against the schedule and weighted by runs:

| Schedule says | Run-weighted pairs |
|---|---|
| neighbours | 34,565,510 |
| cannot judge (a stop is absent from the schedule, or repeated) | 1,834,503 |
| cannot judge (train absent from the schedule) | 69,163 |
| order differs | 39,768 |
| another stop lies between (absent from the delay route) | 18,065 |
| another stop lies between (listed elsewhere in the delay route) | 5,936 |

The ETL computes no section for the last three rows. It keeps pairs the schedule cannot judge. The schedule file is a single snapshot, so this is a check, not proof.

### date: the run's start date
For trains whose schedule terminus is reached on day 2 or later:
- 488,450 of 491,256 origin rows have a terminus row with the **same** date.
- 1,113 of 1,113 trains that start on only one weekday show that same weekday at the terminus. A calendar date at the station would shift it.

So a multi-day run is identified by (`date`, `train_no`).

### delay: unit, and arrival or departure (both inferred)
**Neither is documented by the source.** The files do not say whether `delay` is measured on arrival or departure. What follows is this project's inference.

- **Unit: minutes.** Integers, median 16. The largest value is 525,592, close to the number of minutes in a 365-day year, which looks like a date-rollover error in the source.
- **Reading used: departure delay before the last stop, arrival delay at the last stop.**

Evidence (`reports/route_profile.json`, `by_position` and `intermediate_by_scheduled_halt`):

| Position (delay file numbering) | Negative share | Zero share | Median (min) |
|---|---|---|---|
| origin | 0.007% | 42.7% | 1 |
| intermediate | 0.055% | 12.1% | 18 |
| last stop | 41.6% | 7.3% | 1 |

| Scheduled halt at an intermediate stop | Negative share |
|---|---|
| up to 2 min | 0.012% |
| 3 to 5 min | 0.062% |
| 6 to 15 min | 0.17% |
| over 15 min | 0.47% |

- A train should not leave before its booked time but may arrive early. At the last stop, where only arrival exists, 41.6% of values are negative; at intermediate stops almost none are. That fits departure delay.
- The last step is the weak one. The source might show arrival delay at intermediate stops with early arrivals floored to 0; the data cannot rule that out. The small rise in negative values with longer halts does not settle it.

**Consequences:** the change over a run's final section mixes departure and arrival delay and includes timetable slack. Sections carry `into_last_stop` so that models can separate or exclude them. A section's "added delay" is departure to departure, so it includes any extra time spent in the halt at its second station.

### Out-of-range values
- Minimum is exactly -120 (4 rows at -120, none below), so the source appears to cut off there.
- 15,073 rows exceed 1,440 min; 3,960 of them are within 120 min of a multiple of 1,440, and 9 exceed 500,000.
- The ETL drops delay < -120 or > 1440, and rows with no delay.

## Train numbers and station codes
- Delay and schedule files: all train numbers have 5 characters, leading zeros intact (430 distinct trains in the delay file start with 0).
- train_details.csv has lost them: 6,603 of 7,033 delay-file trains match as is, all 7,033 after padding to 5 digits.
- 8,227 distinct codes in the delay file, all upper-case alphanumeric. 8,158 appear in the schedule, 8,164 in station_full_names.

## Coordinates (datameet stations.json)
- 8,990 features, 8,697 with coordinates.
- Matching: by code first; otherwise by normalised full name, only when exactly one located station has that name in the same zone. Coordinates are never estimated.
- ETL result, over the 8,222 codes left after cleaning: 7,348 matched by code, 4 by name, 870 unmatched. Match rate **89.4%** of stations, **94.4%** of kept rows.
- The coordinates have not been independently checked; some may be wrong.
- The file is old. Renamed stations such as DDU, VGLJ, PRYJ, CSMT and RKMP are among the busiest codes without a code match.

## What a "section" means
A section is one train's stop-to-next-stop pair, identified by (from_code, to_code). A non-stop train produces one long section where a stopping train produces several short ones. It is not a signalling block section.

## ETL result

`.venv/bin/python -m etl.pipeline`, local[6], 4 GB driver: 188.5 s; output sizes are in `etl_metrics.json` (`output_bytes`).

| | Count |
|---|---|
| rows in | 38,428,703 |
| rows kept | 36,539,359 |
| dropped: no delay value | 1,874,271 |
| dropped: delay > 1,440 | 15,073 |
| dropped: delay < -120, duplicate stop, missing key | 0 |
| runs in / with at least one kept stop / with at least one section | 1,895,758 / 1,861,398 / 1,859,368 |
| section observations | 33,964,047 |
| of which into the last stop | 1,752,058 |
| excluded because the schedule has a stop between | 20,155 |
| excluded because the schedule order differs | 37,664 |
| distinct sections | 29,975 |
| section-day rows | 9,779,378 |

Outputs: `stops/`, `sections/`, `section_day/` (partitioned by month) and `stations/`.

## Are the top bottlenecks real?

The first ranking was topped by sections adding about 55 to 68 minutes on nearly every day. `python -m ml.bottlenecks` now checks the top 20 of the unfiltered ranking and writes the evidence to `reports/bottleneck_metrics.json` (`top_20_check`: per train, per month, scheduled minutes and km).

**18 of those 20 are not credible as real losses.** The other two (CPK→NHLG, JAJ→PNBE) are long sections of one train each, and the checks do not contradict them.

| Question | What the data shows, for the 18 |
|---|---|
| Day-rollover or multi-day ETL bug? | No. The ETL subtracts two delay values of one run and uses no clock time. Runs are keyed by start date (see above). The low readings are in the source CSV itself. |
| Missing scheduled halt or longer timetable run? | The timetable gives 5 to 30 minutes for hops of at most 8 km, and no station is listed between (such pairs are already excluded). |
| Timetable change during the year? | Not testable directly: the schedule file is one snapshot. Monthly means move a lot and are in the report. |
| Same value on every run of a train? | No. The per-train standard deviation is 5 to 40 minutes, and the commonest single value covers at most 28% of runs. Only the daily averages look steady. |

**What produces the jump.** Some stations report a delay near zero between neighbours that are far later, often by about an hour. At the section's first station, 22% to 71% of readings are exactly 0. The next section then appears to "add" the whole delay back.

**Clock test.** Scheduled time plus reported delay should never go backwards from one stop to the next. It does on 731,221 of 33,415,693 hops that can be judged. In each of the 18 sections at least 89% of the added minutes are within three stops of such a hop. So at least one reading or timetable entry nearby is wrong. The test cannot say which.

### Flags
A ranked section is marked `likely timetable artefact` if either rule fires (`ml/artefacts.py`; thresholds are a judgement call and are recorded in the report):

- `clock`: mean added ≥ 5 min and at least half of the added minutes are next to a backwards hop.
- `low_variance`: mean added ≥ 10 min and day-to-day standard deviation ≤ 0.25 × mean.

| | Sections |
|---|---|
| ranked (30+ days) | 28,497 |
| flagged `clock` only | 1,026 |
| flagged `low_variance` only | 10 |
| flagged by both | 30 |
| not flagged | 27,431 |

The variance rule alone would have missed almost all of the problem, which is why the clock rule was added.

Flagged sections are ranked separately (`top_20_flagged`, API `flagged=true`). No data is changed or removed. A section that passes both rules is not thereby proven real.

**Effect on the forecast.** The models train and are scored on the same readings, including these low ones. The reported errors are errors against the source's figures, not against the true train position.
