# STATUS (final; 2026-12-13)

## Done (this session)
- A1: forecast page opens on 2026-01-01 · 15091, the earliest date among the 200 runs (tie with 61128
  broken by train number); local export and live forecasts.json agree. It did not change.
- A2: "2,000 stretches reach half" is real: scripts/check_half.py recounts from full Parquet (9,496,848
  section-day rows, no limit): top 1,999 = 49.9965%, top 2,000 = 50.0086%. Nothing to fix.
- B1: pkg_bottleneck.rank_sections takes p_order (share|total|perTrain), sorted before the 500 cut; API
  passes sort through and caches per order; UI already sent it. Live: sort=total top is KGP→SRC (3,892 h).
- B2: compose service env-check exits 1 on any change-me password or JWT secret; Oracle and Grafana wait on it.
- B3: map opens on India at zoom 5 (pan limited to India); table headers aligned; chart label on one line above.
- C: PL/SQL 7/7 blocks, Maven verify (ApiIT 18, unit tests), Vitest 17, pytest 52, check_doc_numbers --all,
  role_check live, ui_review 0 problems at 1440/390 px (local demo build and live site); CI and Pages green.

## Open (details in docs/REVIEW.md)
- Older commits still contain the removed employer name; history not rewritten (no force-push).
- P90 coverage 89.65%, just under 90%; p95 26.6 ms flatters real use; no TLS; zone view partial.
- ApiIT fixture has one section leading in every order, so the order itself is proven by the SQL test.

## Decisions (taken without asking)
- p_order added as a trailing parameter with default 'share', so existing positional callers still work.
- SortTest removed: the in-memory re-sort it tested no longer exists.
- Desktop map height 640 → 680 px so India fits at zoom 5 (whole zoom levels only, to avoid tile seams).
- Grafana port 3000 was taken on this laptop by another container; ran with GRAFANA_PORT=3001 (no file change).
- Playwright used the cached chromium 1255 via UI_REVIEW_CHROME; no browser download.
- RESUME_KIT.md is gitignored and never committed.
