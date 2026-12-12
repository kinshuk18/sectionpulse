"""Profile the raw CSVs and stations.json. Writes reports/data_profile.json.

All columns are read as strings so that bad values are counted, not coerced.
"""
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pyspark.sql import Window
from pyspark.sql import functions as F
from pyspark.sql.types import StringType, StructField, StructType

from etl.session import ROOT, TMP, get_spark

RAW = ROOT / "data" / "raw"
FILES = {
    "combined_delay.csv": ["date", "station_no", "station_name", "delay", "train_no"],
    "combined_schedule.csv": ["station_no", "station_name", "distance_from_origin", "arrival_day",
                              "arrival_time", "departure_day", "departure_time", "train_no"],
    "station_full_names.csv": ["station_name", "station_full_name", "station_zone", "station_address"],
    "train_details.csv": ["train_no", "train_name", "type_code"],
}


def rows(df):
    return [r.asDict() for r in df.collect()]


def read(spark, name):
    with open(RAW / name, encoding="utf-8") as f:
        header = f.readline().strip().split(",")
    if header != FILES[name]:
        raise SystemExit(f"{name}: unexpected header {header}")
    schema = StructType([StructField(c, StringType()) for c in header])
    return spark.read.csv(str(RAW / name), header=True, schema=schema, mode="FAILFAST",
                          escape='"')


def basic(df):
    cols = df.columns
    agg = df.agg(
        F.count(F.lit(1)).alias("rows"),
        *[F.sum(F.col(c).isNull().cast("long")).alias(f"null_{c}") for c in cols],
    ).first().asDict()
    dup = (df.groupBy(*cols).count().where("count > 1")
           .agg(F.count(F.lit(1)).alias("groups"), F.sum(F.col("count") - 1).alias("extra")).first())
    types = {}
    for c in cols:
        r = df.where(F.col(c).isNotNull()).agg(
            F.count(F.lit(1)).alias("n"),
            F.sum(F.col(c).rlike(r"^-?\d+$").cast("long")).alias("int"),
            F.max(F.length(c)).alias("max_len"),
        ).first()
        types[c] = {"all_integer": r["n"] > 0 and r["int"] == r["n"], "max_len": r["max_len"]}
    return {"columns": cols, "rows": agg["rows"],
            "nulls": {c: agg[f"null_{c}"] for c in cols},
            "exact_duplicate_groups": dup["groups"], "exact_duplicate_extra_rows": dup["extra"] or 0,
            "types": types}


def train_no_shape(df):
    d = df.select("train_no").distinct()
    return {
        "distinct": d.count(),
        "length_counts": {str(r["n"]): r["count"] for r in d.groupBy(F.length("train_no").alias("n")).count().collect()},
        "leading_zero": d.where(F.col("train_no").startswith("0")).count(),
        "non_digit": d.where(~F.col("train_no").rlike(r"^\d+$")).count(),
        "distinct_after_lpad5": d.select(F.lpad("train_no", 5, "0")).distinct().count(),
    }


def main():
    t0 = time.time()
    spark = get_spark("profile")
    stage = str(TMP / "stage_delay")
    read(spark, "combined_delay.csv").write.mode("overwrite").parquet(stage)
    delay = spark.read.parquet(stage)
    sched = read(spark, "combined_schedule.csv").cache()
    names = read(spark, "station_full_names.csv").cache()
    details = read(spark, "train_details.csv").cache()
    out = {"files": {n: basic(df) for n, df in zip(FILES, [delay, sched, names, details])}}
    out["train_no"] = {n: train_no_shape(df) for n, df in
                       [("delay", delay), ("schedule", sched), ("details", details)]}

    # ---- delay file
    d = delay.select(
        F.col("date").alias("date_s"), F.try_to_timestamp("date", F.lit("yyyy-MM-dd")).cast("date").alias("date"),
        F.col("station_no").try_cast("int").alias("seq"), F.col("station_name").alias("code"),
        F.col("delay").alias("delay_s"), F.col("delay").try_cast("double").alias("delay"), "train_no")
    r = d.agg(
        F.min("date").alias("date_min"), F.max("date").alias("date_max"),
        F.countDistinct("date").alias("distinct_dates"),
        F.sum((F.col("date").isNull() & F.col("date_s").isNotNull()).cast("long")).alias("bad_date"),
        F.min("delay").alias("delay_min"), F.max("delay").alias("delay_max"),
        F.sum((F.col("delay").isNull() & F.col("delay_s").isNotNull()).cast("long")).alias("bad_delay"),
        F.sum((F.col("delay") != F.floor("delay")).cast("long")).alias("non_integer_delay"),
        F.sum((F.col("delay") < -120).cast("long")).alias("below_minus_120"),
        F.sum((F.col("delay") > 1440).cast("long")).alias("above_1440"),
        F.sum((F.col("delay") < 0).cast("long")).alias("negative"),
        F.sum((F.col("delay") == 0).cast("long")).alias("zero"),
        F.min("seq").alias("seq_min"), F.max("seq").alias("seq_max"),
        F.percentile_approx("delay", [0.01, 0.25, 0.5, 0.75, 0.99], 10000).alias("quantiles"),
    ).first().asDict()
    r["date_min"], r["date_max"] = str(r["date_min"]), str(r["date_max"])
    out["delay_values"] = r
    out["delay_rows_by_month"] = {x["m"]: x["count"] for x in
                                  d.groupBy(F.date_format("date", "yyyy-MM").alias("m")).count().orderBy("m").collect()}

    # keys
    out["keys"] = {}
    for name, key in [("date_train_seq", ["date", "train_no", "seq"]), ("date_train_code", ["date", "train_no", "code"])]:
        g = d.groupBy(*key).agg(F.count(F.lit(1)).alias("n"), F.count_distinct("delay_s").alias("dv"),
                                F.count_distinct("code").alias("cv"), F.count_distinct("seq").alias("sv"))
        out["keys"][name] = rows(g.where("n > 1").agg(
            F.count(F.lit(1)).alias("dup_keys"), F.sum(F.col("n") - 1).alias("extra_rows"),
            F.sum((F.col("dv") > 1).cast("long")).alias("keys_with_conflicting_delay"),
            F.sum((F.col("cv") > 1).cast("long")).alias("keys_with_conflicting_code"),
            F.sum((F.col("sv") > 1).cast("long")).alias("keys_with_conflicting_seq")))[0]

    # ---- runs: shape of station_no
    u = d.dropDuplicates(["date", "train_no", "seq"])
    runs = u.groupBy("date", "train_no").agg(
        F.count(F.lit(1)).alias("n"), F.min("seq").alias("lo"), F.max("seq").alias("hi"),
        F.count("delay").alias("n_delay"))
    sched_len = sched.groupBy("train_no").agg(F.max(F.col("station_no").try_cast("int")).alias("sched_hi"),
                                             F.count(F.lit(1)).alias("sched_n"))
    out["runs"] = rows(runs.join(F.broadcast(sched_len), "train_no", "left").agg(
        F.count(F.lit(1)).alias("runs"),
        F.sum((F.col("lo") == 1).cast("long")).alias("starts_at_1"),
        F.sum((F.col("n") == F.col("hi") - F.col("lo") + 1).cast("long")).alias("contiguous"),
        F.sum((F.col("n_delay") == 0).cast("long")).alias("all_delay_null"),
        F.sum((F.col("n_delay") == F.col("n")).cast("long")).alias("no_delay_null"),
        F.sum(F.col("sched_hi").isNull().cast("long")).alias("train_not_in_schedule"),
        F.sum((F.col("n") == F.col("sched_n")).cast("long")).alias("row_count_equals_schedule"),
        F.sum((F.col("hi") > F.col("sched_hi")).cast("long")).alias("seq_beyond_schedule")))[0]

    # ---- station_no vs schedule order
    s = sched.select("train_no", F.col("station_no").try_cast("int").alias("seq"),
                     F.col("station_name").alias("s_code"),
                     F.col("arrival_day").try_cast("int").alias("arr_day"),
                     F.col("distance_from_origin").try_cast("double").alias("km"),
                     "arrival_time", "departure_time")
    j = u.join(F.broadcast(s), ["train_no", "seq"], "left")
    out["seq_vs_schedule"] = rows(j.agg(
        F.count(F.lit(1)).alias("rows"),
        F.sum(F.col("s_code").isNull().cast("long")).alias("no_schedule_row"),
        F.sum((F.col("s_code") == F.col("code")).cast("long")).alias("code_matches"),
        F.sum((F.col("s_code") != F.col("code")).cast("long")).alias("code_differs")))[0]
    out["codes_per_train_seq"] = {str(x["k"]): x["count"] for x in
                                  u.groupBy("train_no", "seq").agg(F.count_distinct("code").alias("k"))
                                  .groupBy("k").count().collect()}
    w = Window.partitionBy("train_no").orderBy("seq")
    st = s.withColumn("pk", F.lag("km").over(w)).withColumn("ps", F.lag("seq").over(w))
    out["schedule_order"] = rows(st.agg(
        F.sum((F.col("km") < F.col("pk")).cast("long")).alias("distance_decreases"),
        F.sum((F.col("seq") - F.col("ps") > 1).cast("long")).alias("seq_gaps"),
        F.sum((F.col("seq") == F.col("ps")).cast("long")).alias("seq_repeats"),
        F.max("arr_day").alias("max_arrival_day")))[0]
    out["schedule_multi_day_trains"] = s.where("arr_day > 1").select("train_no").distinct().count()

    # ---- station codes
    codes = d.select("code").distinct().cache()
    with open(RAW / "stations.json", encoding="utf-8") as f:
        feats = json.load(f)["features"]
    known = {x["properties"]["code"] for x in feats}
    located = {x["properties"]["code"] for x in feats
               if x["geometry"] and x["geometry"].get("coordinates")}
    per_code = {x["code"]: x["count"] for x in d.groupBy("code").count().collect()}
    scodes = {x[0] for x in sched.select("station_name").distinct().collect()}
    ncodes = {x[0] for x in names.select("station_name").distinct().collect()}
    cs = set(per_code)
    out["station_codes"] = {
        "distinct_in_delay": len(cs),
        "not_matching_A_Z_0_9": sorted(str(c) for c in cs if c is None or not c.isalnum() or c != c.upper())[:30],
        "in_schedule": len(cs & scodes), "in_full_names": len(cs & ncodes),
        "stations_json_features": len(feats), "stations_json_with_coords": len(located),
        "in_stations_json": len(cs & known), "with_coords": len(cs & located),
        "with_coords_row_weighted": sum(per_code[c] for c in cs & located),
        "rows": sum(per_code.values()),
        "top_unmatched": sorted(((c, per_code[c]) for c in cs - located), key=lambda x: -x[1])[:15],
    }
    codes.unpersist()
    out["runtime_seconds"] = round(time.time() - t0, 1)
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "data_profile.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    spark.stop()
    shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    main()
