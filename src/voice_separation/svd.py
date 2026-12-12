"""Full-spectrum reference for the nuclear-norm proximal step."""

from typing import NamedTuple

import numpy as np
from numpy.typing import ArrayLike, NDArray

from ._validation import finite_scalar, real_array


class SVTResult(NamedTuple):
    """Dense proximal point and its surviving, already-shrunk singular values."""

    matrix: NDArray[np.float64]
    singular_values: NDArray[np.float64]


def full_svt(matrix: ArrayLike, threshold: float) -> SVTResult:
    """Shrink all singular values of a real matrix using a full economy SVD.

    Singular values are in descending order. A computed value equal to the
    threshold is discarded. The count and sum of the survivors give the
    effective rank and nuclear norm without a second decomposition.
    """
    array = real_array(matrix, matrix=True)
    threshold = finite_scalar("threshold", threshold, allow_zero=True)
    left, values, right_t = np.linalg.svd(array, full_matrices=False)
    if not np.isfinite(values).all():
        raise FloatingPointError("singular values exceed the float64 range")
    rank = np.count_nonzero(values > threshold)
    shrunk = values[:rank] - threshold
    return SVTResult((left[:, :rank] * shrunk) @ right_t[:rank, :], shrunk)
