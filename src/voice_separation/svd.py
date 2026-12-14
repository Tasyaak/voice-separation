"""Full and fixed-rank singular value thresholding for real matrices."""

from dataclasses import dataclass
from numbers import Integral
from typing import Literal, NamedTuple

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.sparse.linalg import ArpackError, svds

from ._validation import finite_scalar, real_array


class SVTResult(NamedTuple):
    """Dense proximal point and its surviving, already-shrunk singular values."""

    matrix: NDArray[np.float64]
    singular_values: NDArray[np.float64]


def _shrink_triplets(left, values, right_t, threshold) -> SVTResult:
    rank = np.count_nonzero(values > threshold)
    shrunk = values[:rank] - threshold
    return SVTResult((left[:, :rank] * shrunk) @ right_t[:rank, :], shrunk)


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
    return _shrink_triplets(left, values, right_t, threshold)


@dataclass(frozen=True)
class PartialSVTDiagnostics:
    """Guard is the first excluded computed value. The tail bound excludes the guard."""

    target_rank: int
    threshold: float
    method: Literal["arpack", "dense_boundary", "dense_retry", "zero"]
    coverage: Literal["complete", "estimated_covered", "insufficient", "uncertain"]
    guard: float | None
    margin: float
    relative_triplet_residual: float | None = None
    orthogonality_error: float | None = None
    retry_reason: str | None = None
    tail_fro_upper: float | None = None


class PartialSVTResult(NamedTuple):
    """Capped estimate, descending positive shrunk values, and coverage evidence."""

    matrix: NDArray[np.float64]
    singular_values: NDArray[np.float64]
    diagnostics: PartialSVTDiagnostics


def _validate_target_rank(target_rank: int, dimension: int) -> int:
    if isinstance(target_rank, bool) or not isinstance(target_rank, Integral):
        raise TypeError("target_rank must be an integer")
    if not 1 <= target_rank <= dimension:
        raise ValueError(f"target_rank must be between 1 and {dimension}")
    return int(target_rank)


def _arpack_triplets(array: NDArray[np.float64], count: int):
    """Compute and check both singular equations on an entry-scaled matrix."""
    m, n = array.shape
    start = np.random.default_rng(0).standard_normal(min(m, n))
    left, values, right_t = svds(array, k=count, which="LM", solver="arpack", v0=start, tol=0)
    if (
        values.shape != (count,)
        or left.shape != (m, count)
        or right_t.shape != (count, n)
        or not all(np.isfinite(item).all() for item in (left, values, right_t))
        or np.any(values < 0)
        or values.max() == 0
    ):
        raise np.linalg.LinAlgError("invalid leading singular triplets")
    order = np.argsort(values)[::-1]
    left, values, right_t = left[:, order], values[order], right_t[order]
    residual = (
        max(
            np.linalg.norm(array @ right_t.T - left * values),
            np.linalg.norm(array.T @ left - right_t.T * values),
        )
        / values[0]
    )
    identity = np.eye(count)
    orthogonality = max(
        np.linalg.norm(left.T @ left - identity), np.linalg.norm(right_t @ right_t.T - identity)
    )
    limit = 64 * np.finfo(float).eps * max(m, n)
    if not (residual <= limit and orthogonality <= limit):
        raise np.linalg.LinAlgError(
            f"triplet residual={residual:.3e}, orthogonality={orthogonality:.3e}, limit={limit:.3e}"
        )
    # For exact top-q triplets, every remaining value is at most values[-1].
    # A block of individually accurate triplets can still violate this energy budget.
    energy = np.einsum("ij,ij->", array, array)
    tail_energy = energy - values @ values
    roundoff = np.finfo(float).eps * array.size
    slack = 8 * (roundoff + residual + orthogonality) * energy
    remaining = min(m, n) - count
    if tail_energy > remaining * values[-1] ** 2 + slack:
        raise np.linalg.LinAlgError(
            f"leading-subspace energy mismatch: scaled tail energy {tail_energy:.6g} "
            f"exceeds {remaining} * guard^2 + allowance "
            f"({remaining * values[-1] ** 2 + slack:.6g})"
        )
    tail_upper = np.sqrt(max(0.0, tail_energy) + slack)
    return left, values, right_t, float(residual), float(orthogonality), float(tail_upper)


def partial_svt(matrix: ArrayLike, threshold: float, *, target_rank: int) -> PartialSVTResult:
    """Shrink at most target_rank modes. Always inspect diagnostics.coverage.

    One extra triplet probes the cut. A Frobenius energy check can reject a
    missed subspace or leave coverage unresolved when the tail is diffuse.
    A dense retry repairs failed triplets while preserving the requested cap.
    """
    array = real_array(matrix, matrix=True)
    threshold = finite_scalar("threshold", threshold, allow_zero=True)
    dimension = min(array.shape)
    cap = _validate_target_rank(target_rank, dimension)
    scale = max(abs(array.min()), abs(array.max()))
    if scale == 0:
        guard = 0.0 if cap < dimension else None
        info = PartialSVTDiagnostics(cap, threshold, "zero", "complete", guard, 0.0)
        return PartialSVTResult(np.zeros_like(array), np.empty(0), info)

    residual = orthogonality = retry_reason = tail_upper = None
    method = "dense_boundary"
    if cap + 1 < dimension:
        try:
            left, values, right_t, residual, orthogonality, tail_upper = _arpack_triplets(
                array / scale, cap + 1
            )
        except (ArpackError, np.linalg.LinAlgError, FloatingPointError) as error:
            method = "dense_retry"
            retry_reason = f"{type(error).__name__}: {error}"
        else:
            method = "arpack"
            with np.errstate(over="raise"):
                values = values * scale
            # A Frobenius bound may exceed float64 even for representable triplets.
            with np.errstate(over="ignore"):
                tail_upper = float(tail_upper * scale)
    if method != "arpack":
        try:
            left, values, right_t = np.linalg.svd(array, full_matrices=False)
        except np.linalg.LinAlgError as error:
            if retry_reason:
                error.add_note(f"Partial SVD also failed: {retry_reason}")
            raise
    if not np.isfinite(values).all():
        raise FloatingPointError("singular values exceed the float64 range")

    # This band flags ambiguous comparisons. It is not an enclosure of the spectrum.
    margin = max(
        (8 * np.finfo(float).eps * max(array.shape) + (residual or 0.0)) * values[0],
        np.finfo(float).smallest_subnormal,
    )
    guard = float(values[cap]) if cap < dimension else None
    if guard is None:
        coverage = "complete"
    elif abs(guard - threshold) <= margin:
        coverage = "uncertain"
    elif guard > threshold:
        coverage = "insufficient"
    elif tail_upper is not None:
        coverage = "estimated_covered" if tail_upper < threshold - margin else "uncertain"
    else:
        coverage = "complete"
    with np.errstate(over="raise", invalid="raise"):
        output = _shrink_triplets(left[:, :cap], values[:cap], right_t[:cap], threshold)
    if not np.isfinite(output.matrix).all():
        raise FloatingPointError("partial SVT result exceeds the float64 range")
    info = PartialSVTDiagnostics(
        cap,
        threshold,
        method,
        coverage,
        guard,
        float(margin),
        residual,
        orthogonality,
        retry_reason,
        tail_upper,
    )
    return PartialSVTResult(output.matrix, output.singular_values, info)
