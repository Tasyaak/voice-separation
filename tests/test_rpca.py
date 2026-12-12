import numpy as np
import pytest
from numpy.linalg import norm

from voice_separation.rpca import ialm, soft_threshold


def test_soft_threshold_is_signed_and_entrywise():
    values = np.array([[-3, -2, -1, 0], [1, 2, 3, 5]])
    np.testing.assert_array_equal(soft_threshold(values, 2), [[-1, 0, 0, 0], [0, 0, 1, 3]])
    np.testing.assert_array_equal(soft_threshold(values, 0), values)


def test_feasible_first_iterate_still_needs_dual_convergence():
    # M=I_4, lambda=1/2, Y_0=I_4/2, mu_0=5/4. One exact sweep gives
    # L=3I_4/5 and S=2I_4/5. The least-cost feasible split is entirely sparse.
    matrix = np.eye(4)
    first = ialm(matrix, max_iterations=1)
    np.testing.assert_allclose(first.low_rank, 0.6 * matrix)
    np.testing.assert_allclose(first.sparse, 0.4 * matrix)
    np.testing.assert_allclose(first.dual, 0.5 * matrix, atol=1e-14)
    step = first.history[0]
    assert step.primal_residual < 1e-14
    assert step.dual_residual == pytest.approx(0.5)
    assert step.mu == pytest.approx(1.25)
    assert first.stop_reason == "max_iterations" and not first.converged

    second = ialm(matrix, max_iterations=2)
    step = second.history[-1]
    assert step.mu == first.history[0].mu
    assert step.dual_residual == pytest.approx(
        step.mu * norm(second.sparse - first.sparse) / norm(matrix)
    )
    result = ialm(matrix)
    assert result.converged and len(result.history) > 2
    np.testing.assert_allclose(result.low_rank, 0, atol=1e-14)
    np.testing.assert_allclose(result.sparse, matrix)


def test_stationary_sparse_block_still_needs_primal_convergence():
    matrix = np.diag([4.0, 1.0])
    # With lambda=2 the optimum is entirely low rank. The first SVT misses
    # the small diagonal entry, while the sparse update is already stationary.
    result = ialm(matrix, lambda_scale=2 * np.sqrt(2), mu=0.5, rho=1.6)
    first, second = result.history[:2]
    assert first.primal_residual == pytest.approx(1 / np.sqrt(17))
    assert first.dual_residual == 0
    assert first.mu == pytest.approx(0.5)
    assert second.mu == pytest.approx(0.8)
    assert result.converged
    np.testing.assert_allclose(result.low_rank, matrix, atol=1e-14)
    np.testing.assert_array_equal(result.sparse, np.zeros_like(matrix))


def test_mixed_decomposition_has_an_independent_optimality_certificate():
    n = 12
    low_rank = np.ones((n, n))
    sparse = 4 * np.eye(n)
    matrix = low_rank + sparse
    weight = 1 / np.sqrt(n)
    # Dual witness for this particular optimum. Its eigenvalues are 1 along
    # the all-ones direction and c on its orthogonal complement.
    projection = low_rank / n
    c = (n * weight - 1) / (n - 1)
    witness = projection + c * (np.eye(n) - projection)
    assert norm(witness, 2) <= 1 + 1e-14
    assert np.max(np.abs(witness)) <= weight + 1e-14
    optimum = np.sum(witness * matrix)
    assert optimum == pytest.approx(n + 4 * n * weight)

    result = ialm(matrix)
    last = result.history[-1]
    assert result.converged and result.lambda_ == pytest.approx(weight)
    assert last.rank == 1 and last.sparse_nnz == n
    np.testing.assert_allclose(result.low_rank, low_rank, atol=1e-6)
    np.testing.assert_allclose(result.sparse, sparse, atol=1e-6)
    assert last.nuclear_norm == pytest.approx(norm(result.low_rank, "nuc"))
    assert last.sparse_l1_norm == pytest.approx(np.abs(result.sparse).sum())
    # Enforce exact feasibility for the objective comparison.
    feasible_cost = norm(result.low_rank, "nuc") + weight * np.abs(matrix - result.low_rank).sum()
    assert feasible_cost == pytest.approx(optimum, rel=1e-6)


@pytest.mark.parametrize(
    "gain, dual_tolerance, growth", [(1, 0.1, 1.0), (1, 0.125, 1.0), (2, 0.1, 1.6)]
)
def test_lin_penalty_trigger_uses_the_supplied_input_norm(gain, dual_tolerance, growth):
    # For unit gain, one sweep gives diag(L)=(3,0), diag(S)=(1,1/4).
    # Scaling M by g and mu by 1/g gives the same p and d=1/(8g).
    matrix = gain * np.diag([4.0, 1.0])
    first, second = ialm(
        matrix,
        lambda_scale=np.sqrt(2) / 2,
        mu=0.5 / gain,
        dual_tolerance=dual_tolerance,
        max_iterations=2,
    ).history
    assert first.primal_residual == pytest.approx(0.75 / np.sqrt(17))
    assert first.dual_residual == pytest.approx(1 / (8 * gain))
    assert second.mu == pytest.approx(first.mu * growth)


def test_signed_rectangular_recovery_and_reported_residuals():
    rng = np.random.default_rng(43)
    low_rank = rng.normal(size=(36, 2)) @ rng.normal(size=(2, 48))
    sparse = np.zeros_like(low_rank)
    support = rng.choice(sparse.size, 45, replace=False)
    sparse.flat[support] = rng.choice([-8.0, 8.0], size=45)
    matrix = low_rank + sparse
    result = ialm(matrix)
    last = result.history[-1]
    assert result.converged and result.stop_reason == "converged"
    assert last.rank == 2
    assert norm(result.low_rank - low_rank) / norm(low_rank) < 1e-6
    assert norm(result.sparse - sparse) / norm(sparse) < 1e-6
    assert last.primal_residual == pytest.approx(
        norm(matrix - result.low_rank - result.sparse) / norm(matrix)
    )
    assert last.primal_residual < 1e-7 and last.dual_residual < 1e-5
    previous = ialm(matrix, max_iterations=len(result.history) - 1)
    assert previous.stop_reason == "max_iterations"
    assert last.dual_residual == pytest.approx(
        last.mu * norm(result.sparse - previous.sparse) / norm(matrix)
    )
    np.testing.assert_allclose(
        result.dual,
        previous.dual + last.mu * (matrix - result.low_rank - result.sparse),
        atol=1e-13,
    )


@pytest.mark.parametrize("factor", [1e-200, 1e200])
def test_rescaling_the_dual_tolerance_preserves_the_trajectory(factor):
    matrix = np.ones((8, 8)) + 4 * np.eye(8)
    base, scaled = ialm(matrix), ialm(matrix * factor, dual_tolerance=1e-5 / factor)
    assert scaled.converged and len(scaled.history) == len(base.history)
    np.testing.assert_allclose(scaled.low_rank / factor, base.low_rank, atol=1e-12)
    np.testing.assert_allclose(scaled.sparse / factor, base.sparse, atol=1e-12)
    assert scaled.history[-1].mu * factor == pytest.approx(base.history[-1].mu)
    np.testing.assert_allclose(
        [step.dual_residual * factor for step in scaled.history],
        [step.dual_residual for step in base.history],
        rtol=1e-7,
        atol=1e-14,
    )


def test_zero_input_returns_independent_zero_arrays_without_iteration():
    matrix = np.zeros((5, 3), dtype=np.float32)
    result = ialm(matrix)
    assert result.converged and result.stop_reason == "zero_input"
    assert not result.history
    for output in (result.low_rank, result.sparse, result.dual):
        assert output.dtype == np.float64
        np.testing.assert_array_equal(output, matrix)
    assert not np.shares_memory(result.sparse, result.low_rank)


@pytest.mark.parametrize("shape", [(3, 7), (7, 3), (1, 1)])
def test_constant_integer_input_and_iteration_limit_boundary(shape):
    matrix = np.full(shape, -2)
    matrix.setflags(write=False)
    result = ialm(matrix, max_iterations=1)
    assert result.converged and len(result.history) == 1
    assert result.low_rank.dtype == result.sparse.dtype == np.float64
    np.testing.assert_allclose(result.low_rank, matrix)
    np.testing.assert_allclose(result.sparse, 0, atol=1e-14)


@pytest.mark.parametrize("matrix", [[], np.ones(3), np.zeros((0, 2)), [[np.nan]], [[np.inf]]])
def test_invalid_matrix(matrix):
    with pytest.raises(ValueError):
        ialm(matrix)


@pytest.mark.parametrize("matrix", [[[1 + 2j]], [["1"]], [[True]]])
def test_unsupported_dtype(matrix):
    with pytest.raises(TypeError):
        ialm(matrix)


@pytest.mark.parametrize(
    "options, error",
    [
        ({"lambda_scale": 0}, ValueError),
        ({"tolerance": np.nan}, ValueError),
        ({"dual_tolerance": -1}, ValueError),
        ({"mu": np.inf}, ValueError),
        ({"rho": 0.99}, ValueError),
        ({"max_iterations": 0}, ValueError),
        ({"max_iterations": 1.5}, TypeError),
        ({"max_iterations": True}, TypeError),
    ],
)
def test_invalid_parameters_are_rejected_even_on_silence(options, error):
    with pytest.raises(error):
        ialm(np.zeros((3, 2)), **options)
