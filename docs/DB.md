# Oracle schema

Runs as **Oracle AI Database 26ai Free, version 23.26.4.0.0** (`gvenzl/oracle-free:slim`, container limited to 2 GB). Numbers come from `reports/db_metrics.json`, written by `python -m db.setup`.

Only aggregates and dimensions are loaded, never raw rows.

| Object | Rows | Purpose |
|---|---|---|
| dim_station | 8,222 | names, zone, coordinates |
| dim_train / dim_train_stop | 7,032 / 146,703 | route and history per stop |
| dim_section | 29,975 | stop-to-stop pair, cluster label |
| fact_section_day | 9,779,378 | range partitioned by month (13 partitions) |
| mv_section_month | 362,774 | monthly roll-up used by the ranking |
| app_user, refresh_log | | API accounts; refresh history |

`pkg_bottleneck.rank_sections` returns a ref cursor of ranked sections (`p_flagged` picks the unflagged or the likely-artefact list; `p_order` sorts by `share` of days, the default, `total` minutes added or minutes `perTrain`, before the top-500 cut, and any other value raises ORA-20005); `refresh_all` rebuilds the materialized view. Both top 20 lists from Oracle match `ml/bottlenecks.py` (`plsql_ranking_matches_python`).

## Tuning
Median of 5 runs, window June to August 2025, same results before and after. Plans are in `db/plans/`.

| Query | Before | After | Change made |
|---|---|---|---|
| one section's daily series | 81.35 ms | 1.13 ms | local index on (section_id, run_date) |
| ranking, top 25 | 456.22 ms | 79.96 ms | materialized view by month |

Timings come from the latest run on a shared laptop and move between runs (an earlier run gave 18 ms for the tuned ranking). "Before" already had monthly partition pruning; the change shown is the index and the view only.

## Run
    cp .env.example .env        # then set your own passwords
    docker compose --env-file .env -f db/docker-compose.yml up -d
    .venv/bin/pip install -r db/requirements.txt
    .venv/bin/python -m db.setup
    .venv/bin/python -m db.run_tests
