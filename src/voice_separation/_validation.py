"""Input checks shared by the real-valued numerical kernels."""

from numbers import Real

import numpy as np
from numpy.typing import ArrayLike, NDArray


def real_array(values: ArrayLike, *, matrix: bool = False) -> NDArray[np.float64]:
    array = np.asarray(values)
    if matrix and (array.ndim != 2 or array.size == 0):
        raise ValueError("expected a nonempty two-dimensional matrix")
    if array.dtype.kind not in "iuf":
        raise TypeError("expected real integer or floating-point data")
    array = np.asarray(array, dtype=np.float64)
    if not np.isfinite(array).all():
        raise ValueError("input must be finite in float64")
    return array


def finite_scalar(name: str, value: float, *, allow_zero: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a real scalar")
    value = float(value)
    if not np.isfinite(value) or value < 0 or (value == 0 and not allow_zero):
        bound = "nonnegative" if allow_zero else "positive"
        raise ValueError(f"{name} must be finite and {bound}")
    return value
