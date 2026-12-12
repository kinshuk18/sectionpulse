"""Feature definitions shared by training and serving, so they cannot drift apart.

Everything here is known at prediction time: the delays at stops already passed, the
timetable position of the target stop, and history from days before the run.
"""
import numpy as np

FEATURES = [
    "d_cur", "d_prev1", "d_prev3", "d_origin", "trend1",
    "seq_cur", "seq_tgt", "k", "n_stops", "stops_after_tgt", "is_dest", "dow",
    "med_cur", "med_tgt", "p90_cur", "p90_tgt", "hist_n_tgt",
    "d_vs_med", "med_diff", "tgt_spread",
]
# raw columns the builder and the service must supply
RAW = ["date", "d_cur", "d_prev1", "d_prev3", "d_origin", "seq_cur", "seq_tgt", "n_stops",
       "med_cur", "med_tgt", "p90_cur", "p90_tgt", "hist_n_tgt"]


def feature_matrix(cols: dict) -> np.ndarray:
    """cols: {raw name: 1-D array}. Missing values are NaN. `date` is datetime64[D]."""
    c = {n: np.asarray(cols[n], dtype="float32") for n in RAW if n != "date"}
    days = np.asarray(cols["date"], dtype="datetime64[D]").astype("int64")
    c["dow"] = ((days + 3) % 7).astype("float32")  # 0 = Monday; 1970-01-01 was a Thursday
    c["k"] = c["seq_tgt"] - c["seq_cur"]
    c["stops_after_tgt"] = c["n_stops"] - c["seq_tgt"]
    c["is_dest"] = (c["stops_after_tgt"] == 0).astype("float32")
    c["trend1"] = c["d_cur"] - c["d_prev1"]
    c["d_vs_med"] = c["d_cur"] - c["med_cur"]
    c["med_diff"] = c["med_tgt"] - c["med_cur"]
    c["tgt_spread"] = c["p90_tgt"] - c["med_tgt"]
    return np.column_stack([c[n] for n in FEATURES]).astype("float32")
