"""Split-conformal shift for an upper quantile forecast."""
import math

import numpy as np


def conformal_shift(y: np.ndarray, upper: np.ndarray, level: float) -> float:
    """Smallest constant to add to `upper` so that at least ceil((n + 1) * level) of the n
    calibration values are covered. Fit on calibration data only, never on test data."""
    residual = np.sort(np.asarray(y, "float64") - np.asarray(upper, "float64"))
    rank = math.ceil((len(residual) + 1) * level)
    if rank > len(residual):
        raise ValueError("too few calibration rows for this level")
    return float(residual[rank - 1])
