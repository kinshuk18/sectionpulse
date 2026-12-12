# API

Java 21, Spring Boot 3.5.16, Spring Data JPA, Spring Security. OpenAPI UI at `/swagger-ui.html`.
Data is scraped third-party public data, not official CRIS/NTES/RTIS data.

| Endpoint | Role | Source |
|---|---|---|
| POST `/api/auth/login` | public | BCrypt check, returns a 15-minute HS256 JWT; 429 after 5 failures a minute |
| GET `/api/bottlenecks?from=&to=&minDays=&zone=&limit=&flagged=` | VIEWER, CONTROLLER | `pkg_bottleneck.rank_sections`; `flagged=true` lists only likely artefacts |
| GET `/api/zones` | VIEWER, CONTROLLER | JPA |
| GET `/api/sections/{id}/series?from=&to=` | VIEWER, CONTROLLER | JPA |
| GET `/api/trains?q=`, `/api/trains/{trainNo}` | VIEWER, CONTROLLER | JPA |
| POST `/api/forecast` | VIEWER, CONTROLLER | model service; fallback if it fails |
| POST `/api/admin/refresh` | CONTROLLER | `pkg_bottleneck.refresh_all` |

**Fallback:** if the model service does not answer (connect 500 ms, read 1.5 s), the response says `"source": "fallback"`, P50 is the current delay carried forward, and P90 is the larger of that and the historical P90.

**Accounts:** `viewer` and `controller`, with passwords from `.env`.

**Login limit:** 5 failed attempts per client address per 60 s, then 429 with `Retry-After`. Successful logins do not count. The counter is in memory, per instance, and does not stop guessing spread over many addresses.

**Known gaps:** no token revocation (a token stays valid until it expires, at most 15 minutes) and no TLS (local demo).

## Run
    .venv/bin/uvicorn ml.serve:app --port 8000      # from the repo root
    cd api
    ./mvnw spring-boot:run

## Test (Oracle must be running)
    .venv/bin/python -m db.test_schema              # from the repo root
    cd api
    ./mvnw verify
