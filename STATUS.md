# STATUS (Phase 1)

## Done
- Data checks on all four CSVs: docs/DATA.md.
- PySpark ETL (etl/): stops, sections, section-day aggregates, stations in data/processed/.
- Full run: 38,428,703 rows in, 36,539,359 kept; 29,975 sections; 188.5 s; 569 MB.
- Station coordinates: 89.4% of stations, 94.4% of kept rows.
- Fixture tests pass (etl/tests). Counts in reports/etl_metrics.json.

## Broken / limits
- Arrival vs departure delay is inferred, not documented (departure before last stop, arrival at it).
- Final section of a run is biased downward; flagged into_last_stop.
- 870 stations have no coordinates; several are busy renamed ones (DDU, PRYJ, CSMT).
- Schedule file cannot verify adjacency for about 1.9M run-weighted pairs; they are kept.
- No Maven or Gradle on PATH (use the Spring Boot wrapper).

## Next
- Phase 2: models and bottlenecks. Time split: train Feb-Nov 2025, validate Dec 2025, test Jan-Feb 2026.
- Handle into_last_stop separately in bottleneck scores; note sections are stop-to-stop, not block sections.
- Current delay and lag features must use only stops already passed (no leakage).
