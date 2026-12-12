"""SectionPulse ETL: raw CSVs -> Parquet stops, sections, section-day aggregates, stations.

Run from the repo root:  .venv/bin/python -m etl.pipeline

A run is (date, train_no); `date` is the run's start date (see docs/DATA.md).
section_delay_added = delay(next stop) - delay(this stop), only when the two stops have
consecutive station_no, both survive cleaning, and the schedule file does not contradict
that they are neighbours.
"""
import csv
import json
import shutil
import time
from collections import defaultdict
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql.types import DateType, IntegerType, StringType, StructField, StructType

from etl.session import ROOT, TMP, get_spark
from etl.stations import match_stations

DELAY_MIN, DELAY_MAX = -120, 1440

DELAY_SCHEMA = StructType([
    StructField("date", DateType()),
    StructField("station_no", IntegerType()),
    StructField("station_name", StringType()),
    StructField("delay", IntegerType()),
    StructField("train_no", StringType()),
])


def pad_train_no(col):
    """Restore leading zeros to 5 digits. lpad would truncate longer values, so guard it."""
    return F.when(F.length(col) < 5, F.lpad(col, 5, "0")).otherwise(col)


def read_delay(spark: SparkSession, path: Path) -> DataFrame:
    with open(path, encoding="utf-8") as f:
        header = f.readline().strip().split(",")
    if header != DELAY_SCHEMA.fieldNames():
        raise ValueError(f"unexpected header in {path}: {header}")
    return (spark.read.csv(str(path), header=True, schema=DELAY_SCHEMA, mode="FAILFAST",
                           dateFormat="yyyy-MM-dd")
            .select("date", pad_train_no(F.col("train_no")).alias("train_no"), "station_no",
                    F.col("station_name").alias("station_code"), F.col("delay").alias("delay_min")))


def flag_rows(df: DataFrame) -> DataFrame:
    """Add drop_reason (null = keep). Every input row gets exactly one outcome."""
    key = ["date", "train_no", "station_no"]
    dup = Window.partitionBy(*key).orderBy(F.col("delay_min").asc_nulls_last(), "station_code")
    missing_key = (F.col("date").isNull() | F.col("train_no").isNull()
                   | F.col("station_no").isNull() | F.col("station_code").isNull())
    return df.withColumn("_n", F.row_number().over(dup)).withColumn(
        "drop_reason",
        F.when(missing_key, "missing_key")
        .when(F.col("_n") > 1, "duplicate_stop")
        .when(F.col("delay_min").isNull(), "delay_missing")
        .when(F.col("delay_min") < DELAY_MIN, "delay_below_min")
        .when(F.col("delay_min") > DELAY_MAX, "delay_above_max")).drop("_n")


def contradicted_pairs(route, schedule):
    """Adjacent stops in a train's route that the schedule file says are not neighbours.

    route: (train_no, station_no, station_code) distinct over all input rows.
    schedule: (train_no, station_no, station_code).
    Returns [(train_no, from_code, to_code, reason)]. Pairs the schedule cannot judge
    (train or stop absent, or stop repeated) are not returned.
    """
    sched, stops = defaultdict(list), defaultdict(list)
    for train, no, code in sorted(schedule, key=lambda r: (r[0], r[1])):
        sched[train].append(code)
    for train, no, code in route:
        stops[train].append((no, code))
    out = set()
    for train, rows in stops.items():
        pos = defaultdict(list)
        for i, code in enumerate(sched.get(train, [])):
            pos[code].append(i)
        rows.sort()
        for (na, a), (nb, b) in zip(rows, rows[1:]):
            if nb - na != 1 or len(pos.get(a, [])) != 1 or len(pos.get(b, [])) != 1:
                continue
            step = pos[b][0] - pos[a][0]
            if step > 1:
                out.add((train, a, b, "schedule_has_stop_between"))
            elif step <= 0:
                out.add((train, a, b, "schedule_order_differs"))
    return sorted(out)


def build_sections(stops: DataFrame, last_stop: DataFrame) -> DataFrame:
    """stops: kept rows. last_stop: (train_no, last_no) from the full route."""
    w = Window.partitionBy("date", "train_no").orderBy("station_no")
    return (stops
            .withColumn("to_station_no", F.lead("station_no").over(w))
            .withColumn("to_code", F.lead("station_code").over(w))
            .withColumn("delay_to", F.lead("delay_min").over(w))
            .where(F.col("to_station_no") == F.col("station_no") + 1)
            .join(F.broadcast(last_stop), "train_no", "left")
            .select("date", "train_no",
                    F.col("station_no").alias("from_station_no"),
                    F.col("station_code").alias("from_code"), "to_code",
                    F.col("delay_min").alias("delay_from"), "delay_to",
                    (F.col("delay_to") - F.col("delay_min")).alias("section_delay_added"),
                    (F.col("to_station_no") == F.col("last_no")).alias("into_last_stop")))


def section_day(sections: DataFrame) -> DataFrame:
    added, last = F.col("section_delay_added"), F.col("into_last_stop")
    return sections.groupBy("date", "from_code", "to_code").agg(
        F.count(F.lit(1)).alias("n_obs"),
        F.sum((added > 0).cast("int")).alias("n_added"),
        F.sum(added).alias("sum_delay_added"),
        F.avg(added).alias("mean_delay_added"),
        F.percentile_approx(added, 0.5).alias("median_delay_added"),
        # arrival at the last stop behaves differently (docs/DATA.md), so keep it separable
        F.sum(last.cast("int")).alias("n_into_last_stop"),
        F.sum(F.when(last, added).otherwise(0)).alias("sum_delay_added_into_last_stop"))


def dir_bytes(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def read_csv_rows(path: Path):
    with open(path, encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def write_by_month(df: DataFrame, path: Path) -> None:
    (df.withColumn("month", F.date_format("date", "yyyy-MM"))
     .repartition("month").sortWithinPartitions("date", "train_no" if "train_no" in df.columns else "from_code")
     .write.mode("overwrite").partitionBy("month").parquet(str(path)))


def run(spark: SparkSession, raw: Path, out: Path, report: Path, tmp: Path) -> dict:
    t0 = time.time()
    staged = str(tmp / "flagged")
    flag_rows(read_delay(spark, raw / "combined_delay.csv")).write.mode("overwrite").parquet(staged)
    flagged = spark.read.parquet(staged)

    reasons = {r["drop_reason"]: r["count"] for r in flagged.groupBy("drop_reason").count().collect()}
    rows_in = sum(reasons.values())
    rows_kept = reasons.pop(None, 0)
    runs_in = flagged.select("date", "train_no").distinct().count()

    stops = flagged.where("drop_reason is null").drop("drop_reason")
    write_by_month(stops, out / "stops")
    stops = spark.read.parquet(str(out / "stops")).drop("month")

    keyed = flagged.where("drop_reason is null or drop_reason not in ('missing_key', 'duplicate_stop')")
    route = [(r["train_no"], r["station_no"], r["station_code"]) for r in
             keyed.select("train_no", "station_no", "station_code").distinct().collect()]
    schedule = [(r["train_no"].zfill(5), int(r["station_no"]), r["station_name"])
                for r in read_csv_rows(raw / "combined_schedule.csv")]
    bad = contradicted_pairs(route, schedule)
    last = {}
    for train, no, _ in route:
        last[train] = max(no, last.get(train, 0))
    last_df = spark.createDataFrame(sorted(last.items()), "train_no string, last_no int")

    candidates = build_sections(stops, last_df)
    if bad:
        bad_df = F.broadcast(spark.createDataFrame(bad, "train_no string, from_code string, to_code string, reason string"))
        marked = candidates.join(bad_df, ["train_no", "from_code", "to_code"], "left")
    else:
        marked = candidates.withColumn("reason", F.lit(None).cast("string"))
    marked = marked.persist()
    excluded = {r["reason"]: r["count"] for r in marked.groupBy("reason").count().collect()}
    excluded.pop(None, None)
    write_by_month(marked.where("reason is null").drop("reason"), out / "sections")
    marked.unpersist()
    sections = spark.read.parquet(str(out / "sections")).drop("month")

    write_by_month(section_day(sections), out / "section_day")
    s = sections.agg(F.count(F.lit(1)).alias("section_obs"),
                     F.count_distinct("from_code", "to_code").alias("distinct_sections"),
                     F.count_distinct("date", "train_no").alias("runs_with_sections"),
                     F.sum(F.col("into_last_stop").cast("int")).alias("into_last_stop")).first()
    runs_kept = stops.select("date", "train_no").distinct().count()
    section_day_rows = spark.read.parquet(str(out / "section_day")).count()

    rows_per_code = {r["station_code"]: r["count"] for r in stops.groupBy("station_code").count().collect()}
    full_names = {r["station_name"]: (r["station_full_name"], r["station_zone"])
                  for r in read_csv_rows(raw / "station_full_names.csv")}
    with open(raw / "stations.json", encoding="utf-8") as f:
        features = json.load(f)["features"]
    stations = match_stations(rows_per_code, full_names, features)
    spark.createDataFrame(
        stations, "station_code string, station_name string, zone string, lat double, lon double, coord_source string"
    ).coalesce(1).write.mode("overwrite").parquet(str(out / "stations"))
    by_source = defaultdict(int)
    for st in stations:
        by_source[st[5]] += 1
    matched = [st[0] for st in stations if st[5] != "none"]

    metrics = {
        "rows_in": rows_in,
        "rows_kept": rows_kept,
        "rows_dropped": dict(sorted(reasons.items())),
        "rows_dropped_total": sum(reasons.values()),
        "rows_check_ok": rows_in == rows_kept + sum(reasons.values()),
        "runs_in": runs_in,
        "runs_kept": runs_kept,
        "runs_with_sections": s["runs_with_sections"],
        "section_observations": s["section_obs"],
        "section_observations_into_last_stop": s["into_last_stop"],
        "section_observations_excluded_by_schedule": dict(sorted(excluded.items())),
        "distinct_sections": s["distinct_sections"],
        "section_day_rows": section_day_rows,
        "stations": len(stations),
        "stations_matched_by_code": by_source["code"],
        "stations_matched_by_name": by_source["name"],
        "stations_unmatched": by_source["none"],
        "station_match_rate": round(len(matched) / len(stations), 4) if stations else None,
        "station_match_rate_row_weighted":
            round(sum(rows_per_code[c] for c in matched) / rows_kept, 4) if rows_kept else None,
        "output_bytes": {n: dir_bytes(out / n) for n in ("stops", "sections", "section_day", "stations")},
        "runtime_seconds": round(time.time() - t0, 1),
    }
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(metrics, indent=1) + "\n")
    return metrics


def main():
    spark = get_spark("sectionpulse-etl")
    try:
        metrics = run(spark, ROOT / "data" / "raw", ROOT / "data" / "processed",
                      ROOT / "reports" / "etl_metrics.json", TMP)
        print(json.dumps(metrics, indent=1))
    finally:
        spark.stop()
        shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    main()
