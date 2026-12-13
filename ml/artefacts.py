"""Checks for sections whose added delay is probably not a real loss of time.

Two independent rules, either of which marks a section "likely timetable artefact":

low_variance  the day-to-day spread of the added delay is small next to its mean, as a fixed
              timetable or station-list offset would be.
clock         most of the section's added minutes sit next to readings that cannot all be true:
              within three stops, scheduled time plus reported delay goes backwards, i.e. the
              train would have left a later stop before an earlier one.

Neither rule says which reading or timetable entry is wrong.
"""
import numpy as np
import pyarrow as pa
import pyarrow.compute as pc

LOW_VARIANCE_CV = 0.25      # day_std <= 0.25 * mean_added
LOW_VARIANCE_MIN_MEAN = 10  # minutes; below this a small spread means "nothing happens here"
CLOCK_SHARE = 0.5           # share of added minutes that sit next to a contradiction
CLOCK_MIN_MEAN = 5
WINDOW = 3                  # hops looked at on each side


def schedule_minutes(rows) -> dict:
    """{(train_no, code): scheduled departure (arrival at the last stop), minutes from day 1 00:00}.

    None for a station listed twice in a train's schedule: it cannot be told which visit is meant.
    """
    out = {}
    for r in rows:
        dep = r["departure_time"]
        time, day = (dep, r["departure_day"]) if dep else (r["arrival_time"], r["arrival_day"])
        if not time:
            continue
        hours, minutes = time.split(":")[:2]
        key = (r["train_no"].zfill(5), r["station_name"])
        out[key] = None if key in out else (int(day) - 1) * 1440 + int(hours) * 60 + int(minutes)
    return out


def near_contradiction(linked: np.ndarray, backwards: np.ndarray) -> np.ndarray:
    """Rows are stops in run order. linked[i]: row i+1 is the next stop of the same run.
    backwards[i]: the hop i -> i+1 goes back in time. Returns, per hop, whether one of the
    WINDOW hops before or after it (same run, unbroken) goes backwards."""
    n = len(linked)
    near = np.zeros(n, bool)
    before, after = np.ones(n, bool), np.ones(n, bool)
    for k in range(1, min(WINDOW, n - 1) + 1):
        before[k:] &= linked[:-k]
        before[:k] = False
        near[k:] |= before[k:] & backwards[:-k]
        after[:-k] &= linked[k:]
        after[-k:] = False
        near[:-k] |= after[:-k] & backwards[k:]
    return near & linked


def _ordered_clock(stops: pa.Table, schedule: dict):
    """Stops in run order with scheduled time plus reported delay (NaN where the timetable cannot
    say). linked[i]: row i+1 is the next stop of the same run."""
    day = stops["date"].cast(pa.int32()).to_numpy().astype("int64")
    train = stops["train_no"].cast(pa.int32()).to_numpy().astype("int64")
    seq = stops["station_no"].to_numpy().astype("int64")
    key = ((day << 17 | train) << 8) | seq
    order = np.argsort(key)
    key, train, seq = key[order], train[order], seq[order]
    codes = stops["station_code"].combine_chunks().take(pa.array(order)).dictionary_encode()
    code_id, names = codes.indices.to_numpy().astype("int64"), codes.dictionary.to_pylist()
    delay = stops["delay_min"].to_numpy().astype("float64")[order]

    pair = train * 1_000_000 + code_id
    unique, inverse = np.unique(pair, return_inverse=True)
    sched = [schedule.get((f"{k // 1_000_000:05d}", names[k % 1_000_000])) for k in unique.tolist()]
    clock = np.array([np.nan if v is None else v for v in sched], "float64")[inverse] + delay

    linked = np.r_[np.diff(key) == 1, False]
    return order, key, train, seq, code_id, names, delay, clock, linked


def suspect_readings(stops: pa.Table, schedule: dict) -> pa.Table:
    """(date, train_no, station_no) of every suspect reading.

    A reading is suspect if the hop from the previous stop of its run, or to the next one, goes
    backwards in scheduled time plus reported delay. Both ends are marked, because the check
    cannot say which of the two is wrong. A hop that cannot be judged marks nothing. Only the
    row's own run, its two neighbouring stops and the timetable are used.
    """
    order, *_, clock, linked = _ordered_clock(stops, schedule)
    backwards = linked & (np.r_[np.diff(clock), np.nan] < 0)
    suspect = backwards | np.r_[False, backwards[:-1]]
    return stops.select(["date", "train_no", "station_no"]).take(pa.array(order[suspect]))


def clock_shares(stops: pa.Table, schedule: dict, counts: dict | None = None) -> pa.Table:
    """Per (from_code, to_code): share of positive added minutes next to a contradiction.

    stops: date, train_no, station_no, station_code, delay_min. Hops into a train's last stop
    are left out, as in the ranking.
    """
    _, key, train, seq, code_id, names, delay, clock, linked = _ordered_clock(stops, schedule)
    step = np.r_[np.diff(clock), np.nan]
    near = near_contradiction(linked, linked & (step < 0))
    if counts is not None:
        counts["hops"] = int(linked.sum())
        counts["hops_judgeable"] = int((linked & ~np.isnan(step)).sum())
        counts["hops_going_back_in_time"] = int((linked & (step < 0)).sum())
    last = np.zeros(int(train.max()) + 1, "int64")
    np.maximum.at(last, train, seq)
    use = linked & (np.r_[seq[1:], 0] != last[train])

    added = np.maximum(np.r_[np.diff(delay), 0], 0)[use]
    section = (code_id * 1_000_000 + np.r_[code_id[1:], 0])[use]
    unique, inverse = np.unique(section, return_inverse=True)
    total = np.bincount(inverse, weights=added, minlength=len(unique))
    bad = np.bincount(inverse, weights=added * near[use], minlength=len(unique))
    return pa.table({
        "from_code": [names[k // 1_000_000] for k in unique.tolist()],
        "to_code": [names[k % 1_000_000] for k in unique.tolist()],
        "contradicted_share": bad / np.maximum(total, 1),
    })


def reason(mean_added: float, day_std: float | None, contradicted_share: float) -> str | None:
    """None, "low_variance", "clock" or "clock+low_variance"."""
    hits = []
    if mean_added >= CLOCK_MIN_MEAN and contradicted_share >= CLOCK_SHARE:
        hits.append("clock")
    if mean_added >= LOW_VARIANCE_MIN_MEAN and day_std is not None and day_std <= LOW_VARIANCE_CV * mean_added:
        hits.append("low_variance")
    return "+".join(hits) or None


def add_flags(ranked: pa.Table, shares: pa.Table) -> pa.Table:
    by_pair = {(f, t): s for f, t, s in zip(shares["from_code"].to_pylist(), shares["to_code"].to_pylist(),
                                            shares["contradicted_share"].to_pylist())}
    share = [by_pair.get(p, 0.0) for p in zip(ranked["from_code"].to_pylist(), ranked["to_code"].to_pylist())]
    reasons = [reason(*row) for row in zip(ranked["mean_added"].to_pylist(), ranked["day_std"].to_pylist(), share)]
    return (ranked.append_column("contradicted_share", pa.array(share, pa.float64()))
            .append_column("artefact", pa.array(reasons, pa.string())))


def evidence(sections: pa.Table, schedule_rows: list, pairs: list) -> list:
    """What the data shows for each (from_code, to_code): per train, per month, and the timetable.

    sections: observations of at least these pairs, without hops into the last stop.
    """
    sched = {}
    for r in schedule_rows:
        sched.setdefault((r["train_no"].zfill(5), r["station_name"]), r)
    minutes = schedule_minutes(schedule_rows)
    out = []
    for f, t in pairs:
        obs = sections.filter(pc.and_(pc.equal(sections["from_code"], f), pc.equal(sections["to_code"], t)))
        added = obs["section_delay_added"].to_numpy().astype("float64")
        trains = np.array(obs["train_no"].to_pylist())
        months = np.array([d.strftime("%Y-%m") for d in obs["date"].to_pylist()])
        monthly = [float(added[months == m].mean()) for m in sorted(set(months))]
        per_train = []
        for train in sorted(set(trains)):
            a = added[trains == train]
            _, counts = np.unique(a, return_counts=True)
            here, there = sched.get((train, f)), sched.get((train, t))
            known = minutes.get((train, f)) is not None and minutes.get((train, t)) is not None
            per_train.append({
                "train_no": str(train), "runs": len(a), "median_added": float(np.median(a)),
                "std_added": round(float(a.std()), 1),
                "share_of_runs_with_the_commonest_value": round(float(counts.max() / len(a)), 3),
                "scheduled_minutes": minutes[(train, t)] - minutes[(train, f)] if known else None,
                "scheduled_km": (int(there["distance_from_origin"]) - int(here["distance_from_origin"])
                                 if here and there else None),
            })
        out.append({
            "from_code": f, "to_code": t, "observations": len(added),
            "share_reading_zero_at_from": round(float((obs["delay_from"].to_numpy() == 0).mean()), 3),
            "lowest_monthly_mean_added": round(min(monthly), 1),
            "highest_monthly_mean_added": round(max(monthly), 1),
            "trains": per_train,
        })
    return out
