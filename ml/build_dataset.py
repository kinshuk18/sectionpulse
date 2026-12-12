"""Build forecasting examples with Spark from data/processed/stops.

.venv/bin/python -m ml.build_dataset

History (median and P90 delay per train and stop) for a run in month m uses only runs from
months before m. Validation and test runs use history frozen at the end of the train period.
Examples are a sample: per run, one "k stops ahead" pair and one "to destination" pair.
"""
import json
import shutil
import time
from datetime import date
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from etl.session import ROOT, TMP, get_spark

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


def split_column():
    return (F.when(F.col("date") < F.lit(TRAIN_END), "train")
            .when(F.col("date") < F.lit(TEST_START), "val").otherwise("test"))


def run(spark: SparkSession, stops_path: Path, out: Path) -> dict:
    t0 = time.time()
    stops = spark.read.parquet(str(stops_path)).select("date", "train_no", "station_no", "station_code", "delay_min")
    last = stops.groupBy("train_no").agg(F.max("station_no").alias("n_stops"))
    months = [r["m"] for r in stops.select(F.trunc("date", "month").alias("m")).distinct().orderBy("m").collect()]
    hist = history_by_month(stops, months, TRAIN_END)
    hist_path = str(out / "history_by_month")
    hist.write.mode("overwrite").parquet(hist_path)
    hist = spark.read.parquet(hist_path)

    ex = add_context(make_pairs(stops, last), stops, hist).drop("month_start").withColumn("split", split_column())
    ex.repartition("split").write.mode("overwrite").partitionBy("split").parquet(str(out / "examples"))

    # what the service needs: history frozen at the end of the train period, plus the route
    serving = history(stops, TRAIN_END)
    codes = stops.groupBy("train_no", "station_no").agg(F.first("station_code").alias("station_code"))
    (codes.join(serving, ["train_no", "station_no"], "left").join(F.broadcast(last), "train_no")
     .coalesce(1).write.mode("overwrite").parquet(str(out / "serving_history")))
    global_median = (stops.where(F.col("date") < F.lit(TRAIN_END))
                     .agg(F.percentile_approx("delay_min", 0.5, 10000)).first()[0])
    counts = {r["split"]: r["count"] for r in
              spark.read.parquet(str(out / "examples")).groupBy("split").count().collect()}
    meta = {"global_median_train": global_median, "examples": counts,
            "build_seconds": round(time.time() - t0, 1)}
    (out / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    return meta


def main():
    spark = get_spark("ml-dataset")
    try:
        print(json.dumps(run(spark, ROOT / "data" / "processed" / "stops", ROOT / "data" / "processed" / "ml")))
    finally:
        spark.stop()
        shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    main()
