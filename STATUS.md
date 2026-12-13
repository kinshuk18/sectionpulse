# STATUS (plain-language UI for non-technical officers; 2026-12-13)

## Done
- Demo: https://kinshuk18.github.io/sectionpulse/ (Pages, workflow pages.yml). Every change is in both builds.
- New Home tab first: the problem, how to read each tab, possible uses, what this is not, with RTIS data.
- Map: Esri light-grey basemap with English labels; title and one-line key; thin lines coloured by minutes
  lost per train, with a legend; no dots; click a line to open its card; plain filter labels with help text.
- Cards: only one open at a time; a second click or Close hides it (ui.spec.ts tests Summary and Map).
- Full station names with the code in brackets (scripts/export_station_names.py -> station-names.json).
- Forecast: "Likely delay" / "Could be as high as", ▲ legend, "X of Y stops fell within the range",
  earliest run first, "uses only what was known at that station".
- Summary: plain opening sentence, totals in hours and minutes, both columns explained.
- scripts/ui_review.py: screenshots at 1440 and 390 px plus checks; 0 problems; images in docs/img.

## Broken / limits
- Demo is a fixed snapshot. Full system limits unchanged (zone view partial, P90 under 90%, no TLS).
- Full app checked by unit tests and build only; screenshots are of the demo build.

## Decisions (taken without asking)
- CARTO tiles now answer "API key required", so the basemap is Esri World Light Gray (free, with attribution).
- No public URL for the CRIS "mid-section detention" use case was found: Home names it, links cris.org.in.
- "Within the range" = actual at or below "could be as high as" (the forecast has no lower bound).
- Colour bands 8 / 12 / 20 min, near the quartiles of the 500 demo stretches (7.1 / 9.1 / 12.8).
- Card sentences keep their numbers; only the station names in them are rewritten in full.
- station-names.json holds only code and name from station_full_names.csv (no zone or address).
- Run ui_review.py with UI_REVIEW_CHROME set when the installed Playwright browser build differs.

## Next
- Rehearse docs/DEMO.md (updated for Home and Map); resume bullets from reports/.
