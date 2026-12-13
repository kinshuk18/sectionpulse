"""Build forecasting examples with Spark from data/processed/stops.

.venv/bin/python -m ml.build_dataset

Two variants are written, with the same sampled examples and the same `suspect` column
(ml/artefacts.py, suspect_readings):
  data/processed/ml/               history leaves suspect readings out (the served model)
  data/processed/ml_with_suspect/  history uses every reading (kept for comparison)

History (median and P90 delay per train and stop) for a run in month m uses only runs from
months before m. Validation and test runs use history frozen at the end of the train period.
Examples are a sample: per run, one "k stops ahead" pair and one "to destination" pair.
"""
import csv
import json
import shutil
import time
from datetime import date
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from etl.session import ROOT, TMP, get_spark
from ml import artefacts

TRAIN_END = date(2025, 12, 1)   # train: before this
TEST_START = date(2026, 1, 1)   # validation: December 2025; test: from this date on
HORIZONS = [1, 2, 3, 5, 10]


def history(stops: DataFrame, before: date) -> DataFrame:
    return (stops.where(F.col("date") < F.lit(before))
            .groupBy("train_no", "station_no")
            .agg(F.percentile_approx("delay_min", [0.5, 0.9], 1000).alias("q"),
                 F.count(F.lit(1)).alias("n"))
            .select("train_no", "station_no", F.col("q")[0].alias("med"), F.col("q")[1].alias("p90"), "n"))


def history_by_month(stops: DataFrame, months: list, train_end: date) -> DataFrame:
    """One history table per run month; a month never sees itself or anything later."""
    parts, frozen = [], history(stops, train_end).persist()
    for m in months:
        cutoff = min(m, train_end)
        h = frozen if cutoff == train_end else history(stops, cutoff)
        parts.append(h.withColumn("month_start", F.lit(m)))
    out = parts[0]
    for p in parts[1:]:
        out = out.unionByName(p)
    return out


def pick_one(df: DataFrame, salt: int) -> DataFrame:
    """One deterministic pseudo-random row per run."""
    w = Window.partitionBy("date", "train_no").orderBy(F.xxhash64("date", "train_no", "seq_cur", F.lit(salt)))
    return df.withColumn("_r", F.row_number().over(w)).where("_r = 1").drop("_r")


def make_pairs(stops: DataFrame, last: DataFrame) -> DataFrame:
    s = stops.select("date", "train_no", F.col("station_no").alias("seq_cur"), F.col("delay_min").alias("d_cur"))
    s = s.join(F.broadcast(last), "train_no")
    tgt = stops.select("date", "train_no", F.col("station_no").alias("seq_tgt"), F.col("delay_min").alias("y"))
    horizons = F.array(*[F.lit(h) for h in HORIZONS])
    k = F.element_at(horizons, (F.pmod(F.xxhash64("date", "train_no"), F.lit(len(HORIZONS))) + 1).cast("int"))
    ahead = s.withColumn("seq_tgt", F.col("seq_cur") + k).join(tgt, ["date", "train_no", "seq_tgt"])
    ahead = pick_one(ahead, 1).withColumn("kind", F.lit("ahead"))
    dest = (s.where("seq_cur < n_stops").withColumn("seq_tgt", F.col("n_stops"))
            .join(tgt, ["date", "train_no", "seq_tgt"]))
    dest = pick_one(dest, 2).withColumn("kind", F.lit("destination"))
    return ahead.unionByName(dest)


def add_context(pairs: DataFrame, stops: DataFrame, hist: DataFrame) -> DataFrame:
    """Lagged delays (earlier stops only) and history for current and target stops."""
    def lag_table(name, seq_expr):
        return stops.select("date", "train_no", seq_expr.alias("seq_cur"), F.col("delay_min").alias(name))

    out = (pairs
           .join(lag_table("d_prev1", F.col("station_no") + 1), ["date", "train_no", "seq_cur"], "left")
           .join(lag_table("d_prev3", F.col("station_no") + 3), ["date", "train_no", "seq_cur"], "left")
           .join(stops.where("station_no = 1").select("date", "train_no", F.col("delay_min").alias("d_origin")),
                 ["date", "train_no"], "left")
           .withColumn("month_start", F.trunc("date", "month")))
    cur = hist.select("month_start", "train_no", F.col("station_no").alias("seq_cur"),
                      F.col("med").alias("med_cur"), F.col("p90").alias("p90_cur"))
    tgt = hist.select("month_start", "train_no", F.col("station_no").alias("seq_tgt"),
                      F.col("med").alias("med_tgt"), F.col("p90").alias("p90_tgt"),
                      F.col("n").alias("hist_n_tgt"))
    return (out.join(cur, ["month_start", "train_no", "seq_cur"], "left")
            .join(tgt, ["month_start", "train_no", "seq_tgt"], "left"))


def flag_suspect(examples: DataFrame, suspect: DataFrame) -> DataFrame:
    """Adds `suspect`: true if any reading the example uses (current, target, the two lags or
    the origin) is a suspect reading. Every example is kept."""
    used = [F.col("seq_cur"), F.col("seq_tgt"), F.col("seq_cur") - 1, F.col("seq_cur") - 3, F.lit(1)]
    out, flags = examples, []
    for i, seq in enumerate(used):
        name = f"_s{i}"
        hit = suspect.select("date", "train_no", F.col("station_no").alias(f"{name}_seq"), F.lit(True).alias(name))
        out = out.withColumn(f"{name}_seq", seq.cast("int")).join(hit, ["date", "train_no", f"{name}_seq"], "left")
        out = out.drop(f"{name}_seq")
        flags.append(F.coalesce(F.col(name), F.lit(False)))
    any_flag = flags[0]
    for f in flags[1:]:
        any_flag = any_flag | f
    return out.withColumn("suspect", any_flag).drop(*[f"_s{i}" for i in range(len(used))])


def split_column():
    return (F.when(F.col("date") < F.lit(TRAIN_END), "train")
            .when(F.col("date") < F.lit(TEST_START), "val").otherwise("test"))


def run(spark: SparkSession, stops_path: Path, suspect_path: Path, out: Path, drop_from_history: bool) -> dict:
    t0 = time.time()
    stops = spark.read.parquet(str(stops_path)).select("date", "train_no", "station_no", "station_code", "delay_min")
    suspect = spark.read.parquet(str(suspect_path))
    usable = stops.join(suspect, ["date", "train_no", "station_no"], "left_anti") if drop_from_history else stops
    last = stops.groupBy("train_no").agg(F.max("station_no").alias("n_stops"))
    months = [r["m"] for r in stops.select(F.trunc("date", "month").alias("m")).distinct().orderBy("m").collect()]
    hist = history_by_month(usable, months, TRAIN_END)
    hist_path = str(out / "history_by_month")
    hist.write.mode("overwrite").parquet(hist_path)
    hist = spark.read.parquet(hist_path)

    # pairs are picked from all stops, so both variants sample exactly the same examples
    ex = add_context(make_pairs(stops, last), stops, hist).drop("month_start")
    ex = flag_suspect(ex, suspect).withColumn("split", split_column())
    ex.repartition("split").write.mode("overwrite").partitionBy("split").parquet(str(out / "examples"))

    # what the service needs: history frozen at the end of the train period, plus the route
    serving = history(usable, TRAIN_END)
    codes = stops.groupBy("train_no", "station_no").agg(F.first("station_code").alias("station_code"))
    (codes.join(serving, ["train_no", "station_no"], "left").join(F.broadcast(last), "train_no")
     .coalesce(1).write.mode("overwrite").parquet(str(out / "serving_history")))
    global_median = (usable.where(F.col("date") < F.lit(TRAIN_END))
                     .agg(F.percentile_approx("delay_min", 0.5, 10000)).first()[0])
    rows = (spark.read.parquet(str(out / "examples")).groupBy("split")
            .agg(F.count(F.lit(1)).alias("n"), F.sum(F.col("suspect").cast("int")).alias("s")).collect())
    meta = {"global_median_train": global_median, "examples": {r["split"]: r["n"] for r in rows},
            "suspect_examples": {r["split"]: r["s"] for r in rows},
            "build_seconds": round(time.time() - t0, 1)}
    (out / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    return meta


def write_suspect(stops_path: Path, schedule_path: Path, out: Path) -> dict:
    """Suspect reading keys as Parquet, with how many readings each split has."""
    with open(schedule_path, encoding="utf-8", newline="") as f:
        schedule = artefacts.schedule_minutes(list(csv.DictReader(f)))
    stops = pq.read_table(stops_path, columns=["date", "train_no", "station_no", "station_code", "delay_min"])
    suspect = artefacts.suspect_readings(stops, schedule)
    out.mkdir(parents=True, exist_ok=True)
    pq.write_table(suspect, out / "part-0.parquet")

    def by_split(table):
        days = table["date"].to_numpy().astype("datetime64[D]")
        train, test = days < np.datetime64(TRAIN_END), days >= np.datetime64(TEST_START)
        return {"train": int(train.sum()), "val": int((~train & ~test).sum()), "test": int(test.sum())}

    return {"readings": by_split(stops), "suspect_readings": by_split(suspect)}


def main():
    processed = ROOT / "data" / "processed"
    counts = write_suspect(processed / "stops", ROOT / "data" / "raw" / "combined_schedule.csv",
                           processed / "suspect")
    (processed / "suspect_counts.json").write_text(json.dumps(counts, indent=1) + "\n")
    print(json.dumps(counts), flush=True)
    spark = get_spark("ml-dataset")
    try:
        for name, drop in (("ml", True), ("ml_with_suspect", False)):
            print(name, json.dumps(run(spark, processed / "stops", processed / "suspect", processed / name, drop)),
                  flush=True)
    finally:
        spark.stop()
        shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    main()
