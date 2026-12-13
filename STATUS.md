# STATUS (Phases 0-7 done; 2026-12-13)

## Done
- Phase 7 review: leakage, claims, security. Findings in docs/REVIEW.md (blocking fixed, rest open).
- Forecast retrained: served model leaves suspect readings out. Test MAE 16.27 min (all) and
  15.56 (clean) against 22.93 / 22.15 for "delay stays the same". P90 coverage 89.6% / 89.7%.
- The served model is NOT more accurate than the one trained on all readings (15.90 / 15.54).
- Bottlenecks: 28,497 ranked; 27,431 not flagged (14,347 add delay on most days); 1,066 flagged.
- README rewritten for non-technical readers; scripts/check_doc_numbers.py checks every README
  number against reports/*.json, in CI.
- Tests: Python (etl, ml, scripts), API (JUnit + REST Assured on Oracle), web: all pass.

## Broken / limits
- Load p95 at 50 users: 2,526.4 ms before, 26.6 ms after the ranking cache (one repeated filter).
- P90 under 90% on test; one winter test period; clean-test filter uses after-the-fact readings.
- No TLS or token revocation; /actuator/prometheus open but unpublished. 870 stations unmapped.
- No public link found for the CRIS use case; README names it without a link.

## Decisions
- Kept the clean model as served (chosen before test results); its lower accuracy is stated.
- Each session commits only its own paths (review vs latency work).

## Run
- docker compose up -d --build (UI :4200, Grafana :3000). Never run Spark while it is up.
- Data rebuild: etl.pipeline, ml.build_dataset, ml.train, ml.bottlenecks, then FORCE_RELOAD.

## Next
- Load test with varied filters; resume bullets from reports/; Flutter only if ahead.
