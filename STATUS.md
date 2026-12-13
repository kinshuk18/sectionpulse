# STATUS (officer views added; 2026-12-13)

## Done
- Summary page, section card, API /api/insights/*, README section, docs/HANDOUT.md, docs/DEMO.md.
- Concentration: top 10 credible sections 1.6% of added minutes, top 20 2.8%.
- Earlier: ETL, forecast (test MAE 16.27 vs 22.93 carry-forward), Oracle + PL/SQL, secured API, map.

## Broken / limits
- Zone view is very partial: 17,659 of 27,431 credible sections left out; only 1 of the top 20 placed.
- Map zone column (second station file) and Summary zones (stations.json) come from different sources.
- Monthly bars under the card include last-stop hops (card does not). "Section" is a stop-to-stop pair of a train, not a piece of track.
- P90 under 90% on test; one winter test period. No TLS or token revocation. 870 stations unmapped.
- Load p95 (26.6 ms, one repeated filter) was not re-run after this change.

## Decisions (taken without asking)
- "Top" and "lost time" mean total added minutes (net, over all runs), not persistence rank.
- Credible = 30+ days and not flagged. Concentration counts only sections that add delay on balance.
- Solid zone match = exact code in stations.json with a zone, not contradicted by station_full_names;
  both ends in the same zone. No fallback to other sources.
- Small sample = under 90 days or under 100 train runs: no card, hidden from the map list by default.
- Month view uses the top 10 by total minutes, weighted by train runs.
- reports/section_cards.json (per-section aggregates) is committed and excluded from the number check.

## Run
- docker compose up -d --build (UI :4200). Grafana :3000 clashes with a local open-webui: set GRAFANA_PORT.
- Data rebuild: etl.pipeline, ml.build_dataset, ml.train, ml.bottlenecks, ml.officer_views; restart the API.

## Next
- Rehearse docs/DEMO.md; decide on a better zone source; resume bullets from reports/.
