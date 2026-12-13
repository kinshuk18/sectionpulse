"""Small hand-made inputs for concentration, zones, months and cards. No real data needed."""
import datetime as dt

import pyarrow as pa

from ml import officer_views as ov

AB, BC, CD, DA = ("A", "B"), ("B", "C"), ("C", "D"), ("D", "A")
TOTALS = {
    AB: {"2025-05": (10, 100), "2025-06": (10, 300)},   # 400 minutes
    BC: {"2025-05": (10, 100)},                         # 100
    CD: {"2025-06": (50, -20)},                         # makes up time
    DA: {"2025-05": (5, 500)},                          # 500
}


def describe(k):
    return {"from_code": k[0], "to_code": k[1]}


def test_totals_leave_out_hops_into_the_last_stop():
    day = pa.table({
        "date": pa.array([dt.date(2025, 5, 1), dt.date(2025, 5, 2), dt.date(2025, 6, 1)]),
        "from_code": ["A"] * 3, "to_code": ["B"] * 3,
        "n_obs": [3, 2, 1], "sum_delay_added": [30, 10, 7],
        "n_into_last_stop": [1, 0, 1], "sum_delay_added_into_last_stop": [12, 0, 7],
    })
    assert ov.section_totals(day) == {AB: {"2025-05": (4, 28)}}


def test_concentration_ignores_sections_that_make_up_time():
    ordered = ov.by_minutes([AB, BC, CD, DA], TOTALS)
    assert ordered == [DA, AB, BC]
    got = ov.concentration(ordered, TOTALS)
    assert got["total_minutes"] == 1000 and got["sections_adding_delay"] == 3
    assert got["top_10"] == {"share": 1.0, "minutes": 1000, "train_runs": 35}
    assert got["sections_making_up_half"] == 1


def test_concentration_share_of_top_10():
    totals = {(str(i), "X"): {"2025-05": (1, 10)} for i in range(40)}
    got = ov.concentration(ov.by_minutes(list(totals), totals), totals)
    assert (got["top_10"]["share"], got["top_20"]["share"]) == (0.25, 0.5)


def feature(code, zone):
    return {"properties": {"code": code, "zone": zone}}


def test_solid_zone_needs_a_zone_and_no_contradiction():
    features = [feature("A", "NR"), feature("B", "ECoR"), feature("C", "?"), feature("D", None), feature("E", "CR")]
    assert ov.solid_zones(features, {"B": "ECOR", "E": "WR"}) == {"A": "NR", "B": "ECOR"}


def test_zone_view_counts_what_it_leaves_out():
    zone_of = {"A": "NR", "B": "NR", "C": "CR", "D": "CR"}
    got = ov.zone_view([AB, BC, CD, ("A", "Z")], TOTALS | {("A", "Z"): {"2025-05": (1, 1)}}, zone_of, describe)
    assert (got["stations"], got["stations_matched"]) == (5, 4)
    assert (got["sections_included"], got["sections_left_out"]) == (2, 2)
    assert (got["left_out_station_not_matched"], got["left_out_crosses_two_zones"]) == (1, 1)
    assert got["top_20_sections_included"] == 1     # only AB
    assert got["minutes_included_share"] == round(400 / 501, 4)   # AB and CD are placed; CD adds nothing
    assert [z["zone"] for z in got["zones"]] == ["NR", "CR"]
    assert got["zones"][0]["minutes_per_train_run"] == 20.0
    assert got["zones"][1]["top_sections"] == []   # it only makes up time


def test_month_view_weights_by_train_runs_and_names_the_worst():
    got = ov.month_view([AB, BC], TOTALS, describe)
    assert [(r["month"], r["minutes_per_train_run"]) for r in got["overall"]] == [("2025-05", 10.0), ("2025-06", 30.0)]
    assert got["statement"].startswith("Across these 2 sections, trains lost the most time on average in June 2025")
    assert got["label"] == "Pattern, not cause."
    assert [m["month"] for m in got["sections"][1]["months"]] == ["2025-05"]


def test_small_samples_get_no_card():
    totals = {AB: {"2025-05": (200, 1000)}, BC: {"2025-05": (99, 10)}, CD: {"2025-05": (200, 10)}}
    stats = {AB: (90, 0.5), BC: (90, 0.5), CD: (89, 0.5)}
    assert ov.cards([AB, BC, CD], stats, totals, {AB: 3, BC: 1, CD: 1}) == {"A|B": [90, 200, 3, 5.0, 0.5]}
