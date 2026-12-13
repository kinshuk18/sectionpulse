# STATUS (public demo live; 2026-12-13)

## Done
- Demo: https://kinshuk18.github.io/sectionpulse/ (GitHub Pages, workflow pages.yml). CI and pages green.
- scripts/export_demo.py -> web/public/demo/: 500 sections, 507 cards, 200 test runs, 2,847 forecasts, 2.67 MB.
- Angular `demo` configuration: no login, banner, no zone view, checked at 390 px width.
- Earlier: summary page, section cards, forecast (test MAE 16.27 vs 22.93), Oracle + PL/SQL, secured API.

## Broken / limits
- Demo is a fixed snapshot: full year only, no date or zone filter, past runs instead of a live forecast.
- Demo data changes only when the script is re-run locally and committed.
- On phones the wide tables scroll sideways.
- Full system: zone view very partial; P90 under 90% on test; one winter test period; no TLS or token
  revocation; 870 stations unmapped; load p95 not re-run since the summary change.

## Decisions (taken without asking)
- Demo sections: not flagged, 90+ days and 100+ train runs, top 500 by persistence.
- Forecast runs: random (seed 7) from test runs with 5+ stops; forecast made at a random first-half stop;
  suspect readings not filtered out, so the sample is not picked to look good.
- The snapshot includes reported delays for those 200 runs (a small excerpt of the scraped data, needed
  to show actuals). README wording changed to say so. Remove forecasts.json if that is not wanted.
- Hash URLs (#/summary) so that reload works on Pages. Normal build leaves the snapshot files out.
- NOTES.md is gitignored, so its new section is local only.

## Run
- Full system: docker compose up -d --build (UI :4200). Grafana :3000 clashes with a local open-webui.
- Demo locally: cd web; npx ng serve --configuration development,demo (or build production,demo).
- Data rebuild: etl.pipeline, ml.build_dataset, ml.train, ml.bottlenecks, ml.officer_views, export_demo.

## Next
- Rehearse docs/DEMO.md; decide on a better zone source; resume bullets from reports/.
