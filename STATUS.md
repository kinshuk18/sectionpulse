# STATUS (Phase 4 done)

## Done
- Phase 1: data checks (docs/DATA.md), PySpark ETL, 38,428,703 rows in, 36,539,359 kept.
- Phase 2 (docs/ML.md): P50/P90 LightGBM, bottleneck ranking, FastAPI service, tests pass.
- Phase 3 (docs/DB.md): Oracle 23.26.4 (26ai Free), 9,779,378 fact rows, PL/SQL tests pass.
- Phase 4 (docs/API.md): Spring Boot API; 2 unit + 11 REST Assured tests pass.
- Test MAE 15.90 min vs 22.93 carry-forward and 28.07 historical median (n=363,351).

## Broken / limits
- P90 coverage 86.2% on test, below the 90% target.
- Arrival vs departure delay is inferred. Top bottlenecks may be source timetable artefacts.

## Decisions (overnight run)
- Excluded sections the schedule file contradicts; kept those it cannot judge.
- Forecast examples are sampled (2 per run); history for a month uses earlier months only.
- Spring Boot 3.5.16 (SPEC says 3; Initializr offers only 4.x now).
- API tests use a separate Oracle schema with hand-made rows; forecast fallback = carry forward.

## Next
- Phase 5 Angular (web/). Do not start Phase 6.
- Oracle: docker compose --env-file .env -f db/docker-compose.yml up -d (never alongside Spark).
- API tests: python -m db.test_schema, then cd api and ./mvnw verify.
- Rebuild: etl.pipeline, ml.build_dataset, ml.train, ml.bottlenecks (all `.venv/bin/python -m`).
