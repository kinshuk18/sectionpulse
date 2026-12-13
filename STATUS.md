# STATUS (final session; 2026-12-13)

## Done
- A: no employer wording in tracked files; neutral "railway operations and planning in India"; disclaimer
  "not official NTES or RTIS data" kept; section renamed "With live locomotive GPS data (such as RTIS)".
- B (demo and full app): Map fits India; one shared ranking for Map and Summary with "Sort by" (total hours
  default); plain Summary headline plus "Details"; "stretch" everywhere; daily chart with month axis, y label,
  dashed zero; "Feb 2025" months; forecast shows "N min early", a simple-guess column, "closer than the simple
  guess at X of Y stops" and overall figures; tagline; Home opens with 3 figures from headline.json.
- C: docs/REVIEW.md (leakage evidence, figures, security, p95); `check_doc_numbers --all` covers README, docs,
  web page text and headline.json, now in CI; scripts/role_check.py passed live as VIEWER and CONTROLLER.
- D: README reordered for a quick read; repo description, topics and homepage set with gh.
- Playwright review: 0 problems at 1440 and 390 px, local demo build and live site.

## Broken / open (details in docs/REVIEW.md)
- Full app: "Total hours" and "Minutes per train" re-sort the PL/SQL package's top 500 by share of days.
- Older commits still contain the removed employer name (11 commits by -S, 0 by --grep); not rewritten.
- Unchanged: P90 coverage just under 90%, p95 flatters real use, no TLS, zone view partial.

## Decisions (taken without asking)
- A1: forecast page default is unchanged: 2026-01-01 · 15091, the earliest date (tie with 61128 broken by train number).
- A2: "2,000 stretches reach half" is real, not a cap: scripts/check_half.py on full data, top 1,999 = 49.9965%, top 2,000 = 50.0086%.
- Coverage shown to two decimals (89.65%, 89.73%): 0.8965 read as 89.6% or 89.7% depending on rounding.
- Demo snapshot keeps the top 500 for each of the three orders (1,248 stretches) so each order is true.
- API gets `sort=share|total|perTrain`; changing the PL/SQL package was left for later (risk, time).
- headline.json is generated from reports by scripts/export_headline.py; no figure typed into templates.
- Related work cited by arXiv id after checking both abstracts (RSTGCN; Gaurav and Srivastava 2018).

## Next
- Add an order parameter to rank_sections in db/sql/03_package.sql, then drop the open item above.
