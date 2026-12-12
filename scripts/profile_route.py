"""Follow-up checks. Writes reports/route_profile.json.

1. Are neighbouring station_no values neighbouring stops, judged against the schedule file?
2. Arrival or departure delay at intermediate stops (negative share by scheduled halt).
3. Shape of the out-of-range delay values.
4. Whether zero-padded train numbers in train_details match the delay file.
"""
import json
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pyspark.sql import functions as F

from etl.session import ROOT, TMP, get_spark

RAW = ROOT / "data" / "raw"


def csv(spark, name):
    return spark.read.csv(str(RAW / name), header=True, escape='"')  # all strings


def hhmm(col):
    return F.split(col, ":")[0].cast("int") * 60 + F.split(col, ":")[1].cast("int")


def main():
    spark = get_spark("route-profile")
    stage = str(TMP / "stage_delay")
    csv(spark, "combined_delay.csv").select(
        "date", "train_no", F.col("station_no").cast("int").alias("seq"),
        F.col("station_name").alias("code"), F.col("delay").cast("int").alias("delay"),
    ).write.mode("overwrite").parquet(stage)
    d = spark.read.parquet(stage)
    out = {}

    # 1. route adjacency (station code per (train, seq) is constant, see data_profile.json)
    route = d.groupBy("train_no", "seq", "code").count().collect()
    sched_rows = csv(spark, "combined_schedule.csv").collect()
    sched = defaultdict(list)
    for r in sorted(sched_rows, key=lambda r: (r["train_no"], int(r["station_no"]))):
        sched[r["train_no"]].append(r["station_name"])
    trains = defaultdict(list)
    for r in route:
        trains[r["train_no"]].append((r["seq"], r["code"], r["count"]))
    pairs, weighted = Counter(), Counter()
    for train, stops in trains.items():
        stops.sort()
        pos = defaultdict(list)
        for i, c in enumerate(sched.get(train, [])):
            pos[c].append(i)
        in_route = {c for _, c, _ in stops}
        for (_, a, na), (_, b, nb) in zip(stops, stops[1:]):
            if train not in sched:
                k = "train_not_in_schedule"
            elif len(pos.get(a, [])) != 1 or len(pos.get(b, [])) != 1:
                k = "a_stop_not_in_schedule_or_repeated"
            else:
                i, j = pos[a][0], pos[b][0]
                if j - i == 1:
                    k = "adjacent_in_schedule"
                elif j <= i:
                    k = "order_conflicts_with_schedule"
                elif any(c in in_route for c in sched[train][i + 1:j]):
                    k = "schedule_has_stops_between_listed_elsewhere_in_route"
                else:
                    k = "schedule_has_stops_between_absent_from_route"
            pairs[k] += 1
            weighted[k] += min(na, nb)
    out["adjacent_pairs_by_train_route"] = dict(pairs)
    out["adjacent_pairs_weighted_by_runs"] = dict(weighted)

    # 2. negative and zero share at intermediate stops by scheduled halt length
    s = csv(spark, "combined_schedule.csv").select(
        "train_no", F.col("station_name").alias("code"),
        F.pmod(hhmm("departure_time") - hhmm("arrival_time"), F.lit(1440)).alias("halt"))
    s = s.where("halt is not null").dropDuplicates(["train_no", "code"])
    halt = (F.when(F.col("halt") <= 2, "1: <=2 min").when(F.col("halt") <= 5, "2: 3-5 min")
            .when(F.col("halt") <= 15, "3: 6-15 min").otherwise("4: >15 min"))
    j = d.where("delay between -120 and 1440").join(F.broadcast(s), ["train_no", "code"])
    out["intermediate_by_scheduled_halt"] = [r.asDict() for r in j.groupBy(halt.alias("halt")).agg(
        F.count(F.lit(1)).alias("rows"),
        F.avg((F.col("delay") < 0).cast("double")).alias("negative_share"),
        F.avg((F.col("delay") == 0).cast("double")).alias("zero_share"),
        F.percentile_approx("delay", 0.5).alias("median")).orderBy("halt").collect()]

    # position taken from the delay file's own numbering
    last = d.groupBy("train_no").agg(F.max("seq").alias("last_seq"))
    p = d.join(F.broadcast(last), "train_no").withColumn(
        "pos", F.when(F.col("seq") == 1, "1 origin").when(F.col("seq") == F.col("last_seq"), "3 last stop")
        .otherwise("2 intermediate"))
    out["by_position"] = [r.asDict() for r in p.groupBy("pos").agg(
        F.count(F.lit(1)).alias("rows"), F.count("delay").alias("delay_present"),
        F.avg((F.col("delay") < 0).cast("double")).alias("negative_share"),
        F.avg((F.col("delay") == 0).cast("double")).alias("zero_share"),
        F.percentile_approx("delay", 0.5).alias("median")).orderBy("pos").collect()]

    # where do the negative values at intermediate stops sit, relative to the schedule?
    role = spark.createDataFrame(
        [(t, c, "schedule origin or terminus" if i in (0, len(cs) - 1) else "schedule intermediate")
         for t, cs in sched.items() for i, c in enumerate(cs)], "train_no string, code string, role string"
    ).dropDuplicates(["train_no", "code"])
    neg = p.where("pos = '2 intermediate'").join(F.broadcast(role), ["train_no", "code"], "left")
    out["intermediate_by_schedule_role"] = [r.asDict() for r in neg.groupBy(
        F.coalesce("role", F.lit("not in schedule")).alias("role")).agg(
        F.count("delay").alias("delay_present"),
        F.sum((F.col("delay") < 0).cast("long")).alias("negative")).orderBy("role").collect()]

    # meaning of date: origin vs the schedule's terminus station, reached on day 2 or later
    far = spark.createDataFrame(
        [(r["train_no"], r["station_name"], int(r["arrival_day"])) for r in sched_rows
         if r["station_name"] == sched[r["train_no"]][-1] and int(r["arrival_day"]) >= 2],
        "train_no string, code string, days int").dropDuplicates(["train_no"])
    origin = d.where("seq = 1").join(F.broadcast(far.select("train_no", "days")), "train_no")
    end = d.join(F.broadcast(far), ["train_no", "code"]).where("seq > 1")
    same = origin.join(end.select("train_no", "date"), ["train_no", "date"], "left_semi").count()
    wo = origin.groupBy("train_no").agg(F.collect_set(F.dayofweek(F.to_date("date"))).alias("o"))
    we = end.groupBy("train_no").agg(F.collect_set(F.dayofweek(F.to_date("date"))).alias("e"))
    weekly = wo.where(F.size("o") == 1).join(we, "train_no")
    out["date_meaning"] = {
        "multi_day_origin_rows": origin.count(), "with_terminus_row_on_same_date": same,
        "weekly_trains": weekly.count(),
        "weekly_trains_same_weekday_at_both_ends": weekly.where(F.array_sort("o") == F.array_sort("e")).count()}

    # 3. out-of-range values
    big = d.where("delay > 1440")
    out["above_1440"] = big.agg(
        F.count(F.lit(1)).alias("rows"),
        F.sum((F.abs(F.col("delay") - F.round(F.col("delay") / 1440) * 1440) <= 120).cast("long"))
        .alias("within_120_of_a_multiple_of_1440"),
        F.sum((F.col("delay") > 500000).cast("long")).alias("above_500000"),
    ).first().asDict()
    out["exactly_minus_120"] = d.where("delay = -120").count()
    out["minus_119_to_minus_100"] = d.where("delay between -119 and -100").count()

    # 4. train numbers
    delay_trains = set(trains)
    det = [r["train_no"] for r in csv(spark, "train_details.csv").select("train_no").collect()]
    out["train_details_match"] = {
        "delay_trains": len(delay_trains),
        "matched_as_is": len(delay_trains & set(det)),
        "matched_after_zero_pad": len(delay_trains & {t.zfill(5) for t in det}),
    }
    (ROOT / "reports" / "route_profile.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
    spark.stop()
    shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    main()
