# STATUS (Phases 0-5 done; Phase 6 not started)

## Done (details in docs/DATA, ML, DB, API .md; numbers in reports/)
- ETL: 38,428,703 rows in, 36,539,359 kept. ML: test MAE 15.90 min vs 22.93 carry-forward.
- Oracle 23.26.4 (26ai Free) + PL/SQL; Spring Boot 3.5.16 JWT API; Angular 22 map, table, forecast.
- Passing: pytest 16, PL/SQL 5 blocks, JUnit 2 + REST Assured 11, web 5, UI smoke (scripts/screenshots).

## Broken / limits
- P90 covers 86.2% on test (target 90%). P50 training hit its 1,500-round cap.
- Arrival vs departure delay is inferred. Top bottlenecks may be source timetable artefacts.
- 870 stations without coordinates; the old coordinate file is not independently checked.
- No login rate limit, token revocation or TLS.

## Decisions (overnight run)
- Sections the schedule file contradicts are excluded; unjudgeable pairs kept.
- 2 sampled forecast examples per run; history for a month uses earlier months only.
- Spring Boot 3 kept (SPEC), API tests use a throwaway Oracle schema, fallback = carry forward.
- UI check uses Playwright with system Chrome (scripts/requirements.txt, not an app dependency).

## Resume
- Oracle (stopped now): docker compose --env-file .env -f db/docker-compose.yml up -d
- Never run Spark (etl, ml.build_dataset, pytest etl/ml) while Oracle is up.
- Run: uvicorn ml.serve:app; cd api && ./mvnw spring-boot:run; cd web && npm start
- Data rebuild: etl.pipeline, ml.build_dataset, ml.train, ml.bottlenecks, db.setup

## Next
- Phase 6 compose, monitoring, k6, CI. Phase 7 review (leakage, security, claims) and README.
