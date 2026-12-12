"""Principal Component Pursuit via Lin, Chen and Ma's inexact ALM (Algorithm 5)."""

from dataclasses import dataclass
from numbers import Integral
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.linalg import norm

from ._validation import finite_scalar, real_array
from .svd import full_svt


@dataclass(frozen=True)
class Iteration:
    """One completed sweep. Penalty and objective terms use original input units."""

    mu: float
    primal_residual: float
    dual_residual: float
    rank: int
    sparse_nnz: int
    nuclear_norm: float
    sparse_l1_norm: float


@dataclass(frozen=True)
class RPCAResult:
    """Final primal and dual iterates, effective lambda, and ordered scalar history."""

    low_rank: NDArray[np.float64]
    sparse: NDArray[np.float64]
    dual: NDArray[np.float64]
    lambda_: float
    history: tuple[Iteration, ...]
    stop_reason: Literal["converged", "max_iterations", "zero_input"]

    @property
    def converged(self) -> bool:
        return self.stop_reason != "max_iterations"


def soft_threshold(values: ArrayLike, threshold: float) -> NDArray[np.float64]:
    """Apply the signed entrywise proximal operator of threshold * ||.||_1."""
    array = real_array(values)
    threshold = finite_scalar("threshold", threshold, allow_zero=True)
    return np.sign(array) * np.maximum(np.abs(array) - threshold, 0.0)


def _frobenius_norm(matrix: NDArray[np.float64]) -> float:
    # BLAS nrm2 scales its sum of squares to avoid premature overflow/underflow.
    return norm(matrix.ravel(order="K"), check_finite=False)


def ialm(
    matrix: ArrayLike,
    *,
    lambda_scale: float = 1.0,
    tolerance: float = 1e-7,
    dual_tolerance: float = 1e-5,
    max_iterations: int = 5000,
    mu: float | None = None,
    rho: float = 1.6,
) -> RPCAResult:
    """Solve min ||L||_* + lambda ||S||_1 subject to L + S = M.

    Input is a nonempty finite real matrix, e.g. abs(STFT) with frequency
    along rows and time along columns. Outputs retain its shape and units.
    lambda = lambda_scale / sqrt(max(M.shape)). The initial penalty in input
    units defaults to 1.25 / ||M||_2. The solver uses the matrix as supplied.

    Stop when ||M-L-S||_F / ||M||_F < tolerance AND
    mu_k * ||S_new-S_old||_F / ||M||_F < dual_tolerance. If only the
    second test passes, multiply mu_k by rho for the next sweep (Lin et al.,
    section 4, Eq. 24). The dual test depends on input gain. Use a common
    scaling convention when comparing backends. rho=1 keeps the penalty fixed.
    An exhausted budget returns the last iterate. An all-zero matrix returns
    the exact solution and an empty history.
    """
    data = real_array(matrix, matrix=True)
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

    data_norm = _frobenius_norm(data)
    if not np.isfinite(data_norm):
        raise FloatingPointError("input Frobenius norm exceeds the float64 range")
    if data_norm == 0:
        zero = np.zeros_like(data)
        return RPCAResult(zero, zero.copy(), zero.copy(), lambda_, (), "zero_input")

    with np.errstate(over="raise", divide="raise", invalid="raise"):
        spectral_norm = np.linalg.norm(data, ord=2)
        dual = data / spectral_norm
        max_entry = np.abs(dual).max()
        if max_entry > lambda_:
            dual *= lambda_ / max_entry
        penalty = 1.25 / spectral_norm if mu is None else np.float64(mu)
        sparse = np.zeros_like(data)
        history = []
        reason: Literal["converged", "max_iterations"] = "max_iterations"
        for sweep in range(max_iterations):
            shifted = data + dual / penalty
            low_rank, singular_values = full_svt(shifted - sparse, 1.0 / penalty)
            previous_sparse = sparse
            sparse = soft_threshold(shifted - low_rank, lambda_ / penalty)
            residual = data - low_rank - sparse
            dual += penalty * residual

            primal_residual = _frobenius_norm(residual) / data_norm
            dual_residual = penalty * (_frobenius_norm(sparse - previous_sparse) / data_norm)
            history.append(
                Iteration(
                    mu=penalty,
                    primal_residual=primal_residual,
                    dual_residual=dual_residual,
                    rank=singular_values.size,
                    sparse_nnz=int(np.count_nonzero(sparse)),
                    nuclear_norm=singular_values.sum(),
                    sparse_l1_norm=np.abs(sparse).sum(),
                )
            )
            if dual_residual < dual_tolerance:
                if primal_residual < tolerance:
                    reason = "converged"
                    break
                if sweep + 1 < max_iterations:
                    penalty *= rho
        return RPCAResult(low_rank, sparse, dual, lambda_, tuple(history), reason)
