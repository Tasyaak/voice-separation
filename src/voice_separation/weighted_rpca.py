"""Weighted singular-value penalty for principal component pursuit.

The fixed-weight proximal step minimizes ``sum_i w_i sigma_i(L) + mu/2 ||A-L||_F^2``.
For nondecreasing weights, Gu et al.'s closed form shrinks singular value
``sigma_i`` by ``threshold * w_i``.  The weighted IALM driver keeps the
classical Lin--Chen--Ma initialization, update order, sparse threshold, dual
update and stopping tests; only the low-rank penalty changes.  Passing unit
weights reproduces the classical ``ialm`` and ``full_svt`` trajectory exactly.

The weighted nuclear norm is generally nonconvex, and data-dependent weights
make the outer problem nonconvex as well.  The solver is an empirical
fixed-point iteration, not a global-convergence method.
"""

from dataclasses import dataclass
from numbers import Integral
from typing import Literal, NamedTuple

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.linalg import norm

from ._validation import finite_scalar, real_array
from .rpca import soft_threshold


class WeightedSVTResult(NamedTuple):
    """Weighted proximal point and the spectra needed for reweighting.

    ``singular_values`` contains the full descending input spectrum (length
    ``min(m, n)``).  ``shrunk_singular_values`` is aligned index by index with
    it and contains ``max(sigma_i - threshold * w_i, 0)``.  Trailing zeros mark
    discarded modes, so the returned spectrum is exactly the spectrum of the
    output matrix ``matrix`` and can seed the next reweighting step without a
    second decomposition.
    """

    matrix: NDArray[np.float64]
    singular_values: NDArray[np.float64]
    shrunk_singular_values: NDArray[np.float64]


@dataclass(frozen=True)
class WeightedIteration:
    """One completed sweep. Penalty and objective terms use original input units."""

    mu: float
    primal_residual: float
    dual_residual: float
    rank: int
    sparse_nnz: int
    weighted_nuclear_norm: float
    sparse_l1_norm: float
    weights: tuple[float, ...]


@dataclass(frozen=True)
class WeightedRPCAResult:
    """Final iterates, final reweighted penalty weights, and sweep diagnostics.

    ``weights`` are the weights that would be used by another sweep.  When
    reweighting is enabled they are one update ahead of ``history[-1].weights``.
    For a zero input no sweep runs and ``weights`` is the initial weighting.
    """

    low_rank: NDArray[np.float64]
    sparse: NDArray[np.float64]
    dual: NDArray[np.float64]
    lambda_: float
    weights: NDArray[np.float64]
    weighting: Literal["fixed", "inverse_singular"]
    weight_constant: float | None
    weight_epsilon: float | None
    history: tuple[WeightedIteration, ...]
    stop_reason: Literal["converged", "max_iterations", "zero_input"]
    svd_decompositions: int = 0
    lookahead_svd_decompositions: int = 0

    @property
    def converged(self) -> bool:
        return self.stop_reason != "max_iterations"


def _weights_array(values: ArrayLike, length: int) -> NDArray[np.float64]:
    array = np.asarray(values)
    if array.ndim != 1 or array.size != length:
        raise ValueError(f"weights must be a one-dimensional array of length {length}")
    if array.dtype.kind not in "iuf":
        raise TypeError("weights must contain real integer or floating-point data")
    array = np.asarray(array, dtype=np.float64)
    if not np.isfinite(array).all():
        raise ValueError("weights must be finite in float64")
    if np.any(array < 0):
        raise ValueError("weights must be nonnegative")
    if np.any(np.diff(array) < 0):
        raise ValueError("weights must be sorted in nondecreasing order")
    return array


def weighted_svt(matrix: ArrayLike, threshold: float, weights: ArrayLike) -> WeightedSVTResult:
    """Shrink singular values by ``threshold * weights`` using a full SVD.

    ``weights`` must be a finite, nonnegative, nondecreasing one-dimensional
    array of length ``min(matrix.shape)``.  This ordering is the condition
    under which Gu et al. prove the closed-form weighted proximal solution.
    The returned matrix retains every mode whose shrunk value is strictly
    positive.
    """
    array = real_array(matrix, matrix=True)
    threshold = finite_scalar("threshold", threshold, allow_zero=True)
    weight_array = _weights_array(weights, min(array.shape))
    left, values, right_t = np.linalg.svd(array, full_matrices=False)
    if not np.isfinite(values).all():
        raise FloatingPointError("singular values exceed the float64 range")
    shrunk = np.maximum(values - threshold * weight_array, 0.0)
    keep = shrunk > 0
    return WeightedSVTResult((left[:, keep] * shrunk[keep]) @ right_t[keep, :], values, shrunk)


def weighted_ialm(
    matrix: ArrayLike,
    *,
    weights: ArrayLike | None = None,
    weight_constant: float | None = None,
    weight_epsilon: float | None = None,
    lambda_scale: float = 1.0,
    tolerance: float = 1e-7,
    dual_tolerance: float = 1e-5,
    max_iterations: int = 5000,
    mu: float | None = None,
    rho: float = 1.6,
) -> WeightedRPCAResult:
    """Solve weighted PCP with a fixed-weight proximal map per sweep.

    Pass nondecreasing ``weights`` for controlled fixed-weight comparisons.
    Otherwise pass positive ``weight_constant`` (the paper's ``C``) and
    ``weight_epsilon`` (the paper's ``epsilon``) to use
    ``w_i = C / (sigma_i(L_previous) + epsilon)``, initialized from
    ``L_0 = M`` as in Li, Hu & Wang (2023).  Weights are frozen during a sweep
    and refreshed from the singular values of that sweep's low-rank output.

    All other conventions follow :func:`voice_separation.rpca.ialm`:
    ``lambda = lambda_scale / sqrt(max(M.shape))``, the same dual
    initialization and initial penalty, a low-rank-then-sparse update, the
    sparse threshold ``lambda / mu``, the dual update and both stopping
    residuals, and Lin et al. Eq. (24) conditional penalty growth.  In
    inverse-weight mode the two residual tests are followed by a consistency
    check: one provisional low-rank/sparse update with the refreshed weights
    must reproduce the current iterates before ``converged`` is reported.
    These tests are empirical; they do not prove convergence for the
    nonconvex reweighted objective.  A zero input returns exact zeros and no
    history.
    """
    data = real_array(matrix, matrix=True)
    n_modes = min(data.shape)

    constant_value = 0.0
    epsilon_value = 0.0
    reported_constant: float | None
    reported_epsilon: float | None
    if weights is None:
        if weight_constant is None or weight_epsilon is None:
            raise ValueError("weight_constant and weight_epsilon are required when weights is None")
        constant_value = finite_scalar("weight_constant", weight_constant)
        epsilon_value = finite_scalar("weight_epsilon", weight_epsilon)
        reported_constant = constant_value
        reported_epsilon = epsilon_value
        weighting: Literal["fixed", "inverse_singular"] = "inverse_singular"
        fixed_weights = None
    else:
        if weight_constant is not None or weight_epsilon is not None:
            raise ValueError("weight_constant and weight_epsilon apply only when weights is None")
        fixed_weights = _weights_array(weights, n_modes)
        reported_constant = None
        reported_epsilon = None
        weighting = "fixed"

    lambda_ = finite_scalar("lambda_scale", lambda_scale) / np.sqrt(max(data.shape))
    tolerance = finite_scalar("tolerance", tolerance)
    dual_tolerance = finite_scalar("dual_tolerance", dual_tolerance)
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, Integral):
        raise TypeError("max_iterations must be an integer")
    if max_iterations < 1:
        raise ValueError("max_iterations must be positive")
    if mu is not None:
        mu = finite_scalar("mu", mu)
    rho = finite_scalar("rho", rho)
    if rho < 1:
        raise ValueError("rho must be at least one")
    if lambda_ == 0:
        raise ValueError("effective lambda underflows float64")

    data_norm = norm(data.ravel(order="K"), check_finite=False)
    if not np.isfinite(data_norm):
        raise FloatingPointError("input Frobenius norm exceeds the float64 range")
    if data_norm == 0:
        zero = np.zeros_like(data)
        if fixed_weights is not None:
            initial_weights = fixed_weights.copy()
        else:
            try:
                with np.errstate(over="raise", divide="raise", invalid="raise"):
                    initial_ratio = np.float64(constant_value) / np.float64(epsilon_value)
            except FloatingPointError as error:
                raise FloatingPointError(
                    "initial weight C/epsilon exceeds the float64 range"
                ) from error
            if not np.isfinite(initial_ratio):
                raise FloatingPointError("initial weight C/epsilon exceeds the float64 range")
            initial_weights = np.full(n_modes, float(initial_ratio))
        return WeightedRPCAResult(
            zero,
            zero.copy(),
            zero.copy(),
            lambda_,
            initial_weights,
            weighting,
            reported_constant,
            reported_epsilon,
            (),
            "zero_input",
            0,
            0,
        )

    with np.errstate(over="raise", divide="raise", invalid="raise"):
        # The spectral-norm initialization is one decomposition in either
        # weighting mode. Count it separately from IALM sweeps and lookahead.
        svd_decompositions = 1
        lookahead_svd_decompositions = 0
        if weighting == "inverse_singular":
            initial_spectrum = np.linalg.svd(data, compute_uv=False)
            if not np.isfinite(initial_spectrum).all():
                raise FloatingPointError("singular values exceed the float64 range")
            spectral_norm = initial_spectrum[0]
            current_weights = constant_value / (initial_spectrum + epsilon_value)
        else:
            assert fixed_weights is not None
            spectral_norm = np.linalg.norm(data, ord=2)
            current_weights = fixed_weights.copy()

        dual = data / spectral_norm
        max_entry = np.abs(dual).max()
        if max_entry > lambda_:
            dual *= lambda_ / max_entry
        penalty = 1.25 / spectral_norm if mu is None else np.float64(mu)
        sparse = np.zeros_like(data)
        low_rank = np.zeros_like(data)
        history = []
        reason: Literal["converged", "max_iterations"] = "max_iterations"
        for sweep in range(max_iterations):
            shifted = data + dual / penalty
            low_rank_result = weighted_svt(shifted - sparse, 1.0 / penalty, current_weights)
            svd_decompositions += 1
            low_rank = low_rank_result.matrix
            previous_sparse = sparse
            sparse = soft_threshold(shifted - low_rank, lambda_ / penalty)
            residual = data - low_rank - sparse
            dual += penalty * residual

            shrunk = low_rank_result.shrunk_singular_values
            primal_residual = norm(residual.ravel(order="K"), check_finite=False) / data_norm
            dual_residual = penalty * (
                norm((sparse - previous_sparse).ravel(order="K"), check_finite=False) / data_norm
            )
            history.append(
                WeightedIteration(
                    mu=penalty,
                    primal_residual=primal_residual,
                    dual_residual=dual_residual,
                    # ``int``/``float`` keep this working when NumPy returns a
                    # Python scalar (for example ``np.count_nonzero`` on some
                    # releases) instead of a NumPy scalar with ``.item()``.
                    rank=int(np.count_nonzero(shrunk > 0)),
                    sparse_nnz=int(np.count_nonzero(sparse)),
                    weighted_nuclear_norm=float(current_weights @ shrunk),
                    sparse_l1_norm=float(np.abs(sparse).sum()),
                    weights=tuple(current_weights.tolist()),
                )
            )
            if weighting == "inverse_singular":
                current_weights = constant_value / (shrunk + epsilon_value)

            if dual_residual < dual_tolerance:
                if primal_residual < tolerance:
                    if weighting == "fixed":
                        reason = "converged"
                        break
                    # Inverse weights are refreshed before this test. A sweep
                    # can leave both residuals at zero while the refreshed
                    # weights make the next low-rank update move materially.
                    # Certify convergence only when one provisional update
                    # with those refreshed weights reproduces the current
                    # iterates.
                    shifted_next = data + dual / penalty
                    next_low_rank = weighted_svt(
                        shifted_next - sparse, 1.0 / penalty, current_weights
                    ).matrix
                    svd_decompositions += 1
                    lookahead_svd_decompositions += 1
                    next_sparse = soft_threshold(shifted_next - next_low_rank, lambda_ / penalty)
                    low_rank_change = (
                        norm((next_low_rank - low_rank).ravel(order="K"), check_finite=False)
                        / data_norm
                    )
                    sparse_change = penalty * (
                        norm((next_sparse - sparse).ravel(order="K"), check_finite=False)
                        / data_norm
                    )
                    if low_rank_change < tolerance and sparse_change < dual_tolerance:
                        reason = "converged"
                        break
                elif sweep + 1 < max_iterations:
                    penalty *= rho
        return WeightedRPCAResult(
            low_rank,
            sparse,
            dual,
            lambda_,
            current_weights,
            weighting,
            reported_constant,
            reported_epsilon,
            tuple(history),
            reason,
            svd_decompositions,
            lookahead_svd_decompositions,
        )
