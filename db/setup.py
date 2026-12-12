"""Create the schema, load aggregates and dimensions, capture plans before and after tuning.

.venv/bin/python -m db.setup          (drops and recreates this application's objects)

Needs the ETL, ML dataset, training and bottleneck outputs. No raw rows are loaded.
Writes db/plans/*.txt and reports/db_metrics.json.
"""
import json
import statistics
import time
from datetime import date

import oracledb
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
import pyarrow.parquet as pq

from db.common import ROOT, connect, env, run_file

PROCESSED = ROOT / "data" / "processed"
SQL = ROOT / "db" / "sql"
PLANS = ROOT / "db" / "plans"
BATCH = 50_000


def drop_objects(cur):
    drops = [("MATERIALIZED VIEW", "mv_section_month"), ("PACKAGE", "pkg_bottleneck")] + [
        ("TABLE", t) for t in ("fact_section_day", "dim_train_stop", "dim_train", "dim_section",
                               "dim_station", "app_user", "refresh_log")]
    for kind, name in drops:
        try:
            cur.execute(f"DROP {kind} {name}" + (" PURGE" if kind == "TABLE" else ""))
        except oracledb.DatabaseError as e:
            if e.args[0].code not in (942, 4043, 12003):  # does not exist
                raise


def insert(con, table, columns, rows):
    if not rows:
        return 0
    marks = ",".join(f":{i + 1}" for i in range(len(columns)))
    with con.cursor() as cur:
        for i in range(0, len(rows), BATCH):
            cur.executemany(f"INSERT INTO {table} ({','.join(columns)}) VALUES ({marks})", rows[i:i + BATCH])
    con.commit()
    return len(rows)


def tuples(table: pa.Table, names):
    return list(zip(*[table[n].to_pylist() for n in names]))


def load_dimensions(con):
    counts = {}
    st = pq.read_table(PROCESSED / "stations")
    counts["dim_station"] = insert(
        con, "dim_station", ["station_code", "station_name", "zone_code", "lat", "lon", "coord_source"],
        tuples(st, ["station_code", "station_name", "zone", "lat", "lon", "coord_source"]))

    routes = pq.read_table(ROOT / "models" / "history.parquet")
    details = pacsv.read_csv(
        ROOT / "data" / "raw" / "train_details.csv",
        convert_options=pacsv.ConvertOptions(column_types={c: pa.string() for c in
                                                           ("train_no", "train_name", "type_code")}))
    names = {r["train_no"].zfill(5): (r["train_name"], r["type_code"]) for r in details.to_pylist()}
    n_stops = {r["train_no"]: r["n_stops"] for r in routes.select(["train_no", "n_stops"]).to_pylist()}
    counts["dim_train"] = insert(
        con, "dim_train", ["train_no", "train_name", "type_code", "n_stops"],
        [(t, *names.get(t, (None, None)), n) for t, n in sorted(n_stops.items())])
    counts["dim_train_stop"] = insert(
        con, "dim_train_stop",
        ["train_no", "station_no", "station_code", "median_delay", "p90_delay", "history_runs"],
        tuples(routes, ["train_no", "station_no", "station_code", "med", "p90", "n"]))
    return counts


def load_facts(con):
    """Section ids come from the distinct pairs in section_day; facts load one month at a time."""
    day_dir = PROCESSED / "section_day"
    pairs = pq.read_table(day_dir, columns=["from_code", "to_code"]).group_by(["from_code", "to_code"]).aggregate([])
    pairs = pairs.sort_by([("from_code", "ascending"), ("to_code", "ascending")])
    ids = {key: i + 1 for i, key in enumerate(tuples(pairs, ["from_code", "to_code"]))}
    ranked = pq.read_table(PROCESSED / "ml" / "sections.parquet", columns=["from_code", "to_code", "cluster", "artefact"])
    cluster = {(f, t): (c, a) for f, t, c, a in tuples(ranked, ["from_code", "to_code", "cluster", "artefact"])}
    counts = {"dim_section": insert(con, "dim_section", ["section_id", "from_code", "to_code", "cluster_label",
                                                  "artefact"],
                                    [(i, f, t, *cluster.get((f, t), (None, None))) for (f, t), i in ids.items()])}
    cols = ["n_obs", "n_added", "sum_delay_added", "median_delay_added", "n_into_last_stop",
            "sum_delay_added_into_last_stop"]
    total = 0
    for month in sorted(day_dir.glob("month=*")):
        t = pq.read_table(month)
        sid = [ids[k] for k in zip(t["from_code"].to_pylist(), t["to_code"].to_pylist())]
        dates = t["date"].to_pylist()
        values = [pc.cast(t[c], pa.int64()).to_pylist() for c in cols]
        total += insert(con, "fact_section_day",
                        ["section_id", "run_date", "n_obs", "n_added", "sum_delay_added", "median_delay_added",
                         "n_into_last_stop", "sum_added_last_stop"],
                        list(zip(sid, dates, *values)))
        print(month.name, total, flush=True)
    counts["fact_section_day"] = total
    return counts


# the two reads the API performs, written against the fact table
SERIES = """SELECT run_date, n_obs, sum_delay_added FROM fact_section_day
WHERE section_id = :sid AND run_date >= :d_from AND run_date < :d_to ORDER BY run_date"""
RANK_FACT = """SELECT section_id,
  SUM(CASE WHEN sum_delay_added - sum_added_last_stop > 0 THEN 1 ELSE 0 END) / COUNT(*) AS persistence,
  SUM(sum_delay_added - sum_added_last_stop) / SUM(n_obs - n_into_last_stop) AS mean_added
FROM fact_section_day
WHERE run_date >= :d_from AND run_date < :d_to AND n_obs > n_into_last_stop
GROUP BY section_id HAVING COUNT(*) >= 30
ORDER BY persistence DESC, mean_added DESC, section_id FETCH FIRST 25 ROWS ONLY"""
RANK_MV = """SELECT section_id, SUM(adding_days) / SUM(n_days) AS persistence,
  SUM(sum_added) / SUM(n_obs) AS mean_added
FROM mv_section_month
WHERE month_start >= :d_from AND month_start < :d_to
GROUP BY section_id HAVING SUM(n_days) >= 30
ORDER BY persistence DESC, mean_added DESC, section_id FETCH FIRST 25 ROWS ONLY"""


def measure(con, stage, queries):
    """Save DBMS_XPLAN output and time each query (median of 5 runs after one warm-up)."""
    PLANS.mkdir(exist_ok=True)
    out = {}
    with con.cursor() as cur:
        for name, (sql, binds) in queries.items():
            cur.execute(f"EXPLAIN PLAN SET STATEMENT_ID = '{name}_{stage}' FOR {sql}", binds)
            cur.execute("SELECT plan_table_output FROM TABLE(DBMS_XPLAN.DISPLAY('PLAN_TABLE', :1, 'TYPICAL'))",
                        [f"{name}_{stage}"])
            plan = "\n".join(r[0] or "" for r in cur.fetchall())
            (PLANS / f"{name}_{stage}.txt").write_text(f"-- {stage} tuning\n{sql}\n\n{plan}\n")
            times = []
            for _ in range(6):
                t0 = time.perf_counter()
                cur.execute(sql, binds)
                rows = cur.fetchall()
                times.append((time.perf_counter() - t0) * 1000)
            out[name] = {"median_ms": round(statistics.median(times[1:]), 2), "rows": len(rows), "result": rows}
    return out


def top20_matches_python(con) -> dict:
    """The PL/SQL ranking over the whole year against ml/bottlenecks.py, with and without flags."""
    report = json.loads((ROOT / "reports" / "bottleneck_metrics.json").read_text())
    out = {}
    with con.cursor() as cur:
        for name, flagged in (("top_20", 0), ("top_20_flagged", 1)):
            result = con.cursor()
            cur.callproc("pkg_bottleneck.rank_sections",
                         [date(2025, 2, 1), date(2026, 2, 28), 30, None, 20, flagged, result])
            got = [(r[1], r[2]) for r in result.fetchall()]
            out[name] = got == [(r["from_code"], r["to_code"]) for r in report[name]]
    return out


def main():
    cfg = env()
    with connect("system", cfg["ORACLE_PASSWORD"]) as admin, admin.cursor() as cur:
        cur.execute(f'GRANT CREATE MATERIALIZED VIEW TO {cfg["APP_USER"]}')
    t0 = time.time()
    with connect() as con:
        with con.cursor() as cur:
            drop_objects(cur)
            run_file(cur, SQL / "01_schema.sql")
        counts = load_dimensions(con) | load_facts(con)
        load_seconds = round(time.time() - t0, 1)
        with con.cursor() as cur:
            cur.execute("BEGIN DBMS_STATS.GATHER_SCHEMA_STATS(USER); END;")
            # busiest section, so the series query has real work to do
            cur.execute("SELECT section_id FROM fact_section_day GROUP BY section_id "
                        "ORDER BY SUM(n_obs) DESC, section_id FETCH FIRST 1 ROW ONLY")
            busiest = cur.fetchone()[0]
        window = {"d_from": date(2025, 6, 1), "d_to": date(2025, 9, 1)}
        series = (SERIES, {"sid": busiest, **window})
        before = measure(con, "before", {"section_series": series, "ranking": (RANK_FACT, window)})
        with con.cursor() as cur:
            run_file(cur, SQL / "02_tuning.sql")
            run_file(cur, SQL / "03_package.sql")
        after = measure(con, "after", {"section_series": series, "ranking": (RANK_MV, window)})
        matches = top20_matches_python(con)
        with con.cursor() as cur:
            cur.execute("SELECT product, version_full FROM product_component_version")
            product, version = cur.fetchone()
            cur.execute("SELECT COUNT(*) FROM user_tab_partitions WHERE table_name = 'FACT_SECTION_DAY'")
            partitions = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM mv_section_month")
            counts["mv_section_month"] = cur.fetchone()[0]
            cur.execute("SELECT ROUND(SUM(bytes) / 1048576) FROM user_segments")
            segment_mb = int(cur.fetchone()[0])

    same = {n: before[n]["result"] == after[n]["result"] for n in before}
    for stage in (before, after):
        for q in stage.values():
            del q["result"]
    report = {"oracle_product": product, "oracle_version": version, "rows_loaded": counts,
              "fact_partitions": partitions, "segment_mb": segment_mb, "load_seconds": load_seconds,
              "query_window": {k: str(v) for k, v in window.items()},
              "before_tuning": before, "after_tuning": after, "same_results_before_and_after": same,
              "plsql_ranking_matches_python": matches}
    (ROOT / "reports" / "db_metrics.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
