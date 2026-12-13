# API

Java 21, Spring Boot 3.5.16, Spring Data JPA, Spring Security. OpenAPI UI at `/swagger-ui.html`.
Data is scraped third-party public data, not official NTES/RTIS data.

| Endpoint | Role | Source |
|---|---|---|
| POST `/api/auth/login` | public | BCrypt check, returns a 15-minute HS256 JWT; 429 after 5 failures a minute |
| GET `/api/bottlenecks?from=&to=&minDays=&zone=&limit=&page=&flagged=&sort=` | VIEWER, CONTROLLER | `pkg_bottleneck.rank_sections`, cached per filter and order; `flagged=true` lists only likely artefacts; `sort=share|total|perTrain` is passed to the package (other values: 400) |
| GET `/api/zones` | VIEWER, CONTROLLER | JPA |
| GET `/api/sections/{id}/series?from=&to=` | VIEWER, CONTROLLER | JPA |
| GET `/api/trains?q=`, `/api/trains/{trainNo}` | VIEWER, CONTROLLER | JPA |
| GET `/api/insights/concentration`, `/zones`, `/months` | VIEWER, CONTROLLER | `reports/officer_views.json` |
| GET `/api/insights/cards/{from}/{to}` | VIEWER, CONTROLLER | `reports/section_cards.json` plus daily figures from Oracle; 404 if flagged or under 90 days / 100 train runs |
| POST `/api/forecast` | VIEWER, CONTROLLER | model service; fallback if it fails |
| POST `/api/admin/refresh` | CONTROLLER | `pkg_bottleneck.refresh_all` |

**Summaries:** credible (not flagged) sections only, written by `python -m ml.officer_views` and read when the API starts, so restart it after rebuilding them. `INSIGHTS_DIR` sets the folder.

**Fallback:** if the model service does not answer (connect 200 ms, read 500 ms), the response says `"source": "fallback"`, P50 is the current delay carried forward, and P90 is the larger of that and the historical P90.

**Paging and cache:** `limit` is the page size (1 to 500, default 50) and `page` starts at 0. `X-Total-Count` is the number of rows that can be paged through, at most 500. The API keeps each filter's ranking in memory (Caffeine) for 60 s (`RANKING_CACHE_TTL_SECONDS`), so after a data reload an old ranking can be served for up to that long. A refresh through this API clears it at once.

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
