import numpy as np
import pytest

from voice_separation.rpca import ialm
from voice_separation.svd import full_svt
from voice_separation.weighted_rpca import weighted_ialm, weighted_svt


def _rotated_matrix(shape, spectrum, seed):
    rng = np.random.default_rng(seed)
    left, _ = np.linalg.qr(rng.normal(size=(shape[0], len(spectrum))))
    right, _ = np.linalg.qr(rng.normal(size=(shape[1], len(spectrum))))
    return (left * spectrum) @ right.T


def test_unit_weights_reproduce_full_svt_exactly():
    matrix = _rotated_matrix((7, 5), [5.0, 3.0, 0.5], seed=11)
    reference = full_svt(matrix, 1.0)
    result = weighted_svt(matrix, 1.0, np.ones(5))
    np.testing.assert_array_equal(result.matrix, reference.matrix)
    np.testing.assert_allclose(
        result.singular_values, np.linalg.svd(matrix, compute_uv=False), atol=0
    )
    survivors = reference.singular_values.size
    np.testing.assert_array_equal(
        result.shrunk_singular_values[:survivors], reference.singular_values
    )
    assert np.all(result.shrunk_singular_values[survivors:] == 0)


def test_zero_and_large_weights_have_the_expected_singular_value_effect():
    matrix = np.diag([5.0, 3.0, 1.0])
    no_shrink = weighted_svt(matrix, 1.0, [0.0, 0.0, 0.0])
    np.testing.assert_array_equal(no_shrink.matrix, matrix)
    np.testing.assert_array_equal(no_shrink.shrunk_singular_values, [5.0, 3.0, 1.0])

    mixed = weighted_svt(matrix, 1.0, [0.0, 1.0, 10.0])
    np.testing.assert_array_equal(mixed.shrunk_singular_values, [5.0, 2.0, 0.0])
    np.testing.assert_array_equal(mixed.matrix, np.diag([5.0, 2.0, 0.0]))

    removed = weighted_svt(matrix, 1.0, [100.0, 100.0, 100.0])
    np.testing.assert_array_equal(removed.matrix, np.zeros_like(matrix))
    np.testing.assert_array_equal(removed.shrunk_singular_values, [0.0, 0.0, 0.0])


def test_repeated_singular_values_and_exact_threshold_boundary():
    matrix = np.diag([2.0, 2.0, 1.0, 0.5])
    result = weighted_svt(matrix, threshold=1.0, weights=[0.5, 0.5, 1.0, 2.0])

    np.testing.assert_array_equal(result.singular_values, [2.0, 2.0, 1.0, 0.5])
    np.testing.assert_array_equal(result.shrunk_singular_values, [1.5, 1.5, 0.0, 0.0])
    np.testing.assert_allclose(result.matrix, np.diag([1.5, 1.5, 0.0, 0.0]), atol=1e-14)


def test_decreasing_weights_are_rejected_without_a_qp_fallback():
    # Gu et al.'s closed form requires 0 <= w_1 <= ... <= w_n. Arbitrary
    # weights need a constrained quadratic program and are outside this API.
    matrix = np.diag([5.0, 3.0])
    with pytest.raises(ValueError, match="nondecreasing"):
        weighted_svt(matrix, 1.0, [10.0, 0.0])
    with pytest.raises(ValueError, match="nondecreasing"):
        weighted_ialm(matrix, weights=[10.0, 0.0], max_iterations=1)


def test_all_one_weights_reproduce_the_classical_ialm_trajectory():
    matrix = np.ones((8, 8)) + 4 * np.eye(8)
    options = {
        "lambda_scale": 0.8,
        "tolerance": 1e-8,
        "dual_tolerance": 2e-5,
        "max_iterations": 400,
        "mu": 0.3,
        "rho": 1.4,
    }
    classical = ialm(matrix, **options)
    weighted = weighted_ialm(matrix, weights=np.ones(8), **options)
    assert classical.stop_reason == weighted.stop_reason == "converged"
    assert len(classical.history) == len(weighted.history)
    np.testing.assert_array_equal(weighted.low_rank, classical.low_rank)
    np.testing.assert_array_equal(weighted.sparse, classical.sparse)
    np.testing.assert_array_equal(weighted.dual, classical.dual)
    assert weighted.lambda_ == classical.lambda_
    for expected, actual in zip(classical.history, weighted.history, strict=True):
        assert actual.mu == expected.mu
        assert actual.primal_residual == expected.primal_residual
        assert actual.dual_residual == expected.dual_residual
        assert actual.rank == expected.rank
        assert actual.sparse_nnz == expected.sparse_nnz
        # Different floating-point reductions can perturb this diagnostic
        # in the last bits even when the iterates are identical.
        assert actual.weighted_nuclear_norm == pytest.approx(
            expected.nuclear_norm, rel=1e-12, abs=1e-12
        )
        assert actual.sparse_l1_norm == expected.sparse_l1_norm
        assert actual.weights == (1.0,) * 8


def test_unit_weights_match_ialm_arrays_with_reduction_noise():
    # Regression for the review observation on a seeded 31x21 matrix: the
    # returned arrays match exactly, while the nuclear-norm diagnostic can
    # differ by about 1e-15 because the two implementations reduce differently.
    rng = np.random.default_rng(7)
    matrix = rng.normal(size=(31, 21))
    options = {"max_iterations": 40, "mu": 0.2, "rho": 1.4}
    classical = ialm(matrix, **options)
    weighted = weighted_ialm(matrix, weights=np.ones(21), **options)
    np.testing.assert_array_equal(weighted.low_rank, classical.low_rank)
    np.testing.assert_array_equal(weighted.sparse, classical.sparse)
    np.testing.assert_array_equal(weighted.dual, classical.dual)
    for expected, actual in zip(classical.history, weighted.history, strict=True):
        assert actual.weighted_nuclear_norm == pytest.approx(
            expected.nuclear_norm, rel=1e-12, abs=1e-12
        )


def test_inverse_singular_weights_follow_the_documented_formula():
    matrix = _rotated_matrix((6, 4), [5.0, 4.0, 3.0, 2.0], seed=23)
    constant, epsilon = 0.01, 1.0
    result = weighted_ialm(
        matrix,
        weight_constant=constant,
        weight_epsilon=epsilon,
        max_iterations=1,
    )
    assert result.weighting == "inverse_singular"
    assert result.weight_constant == constant and result.weight_epsilon == epsilon
    initial_spectrum = np.linalg.svd(matrix, compute_uv=False)
    assert result.history[0].weights == pytest.approx(
        tuple(constant / (initial_spectrum + epsilon))
    )
    # Weights are frozen during the sweep and refreshed from the low-rank output.
    # This fixture keeps every mode, so an independent SVD confirms the update.
    independent_spectrum = np.linalg.svd(result.low_rank, compute_uv=False)
    np.testing.assert_allclose(
        result.weights, constant / (independent_spectrum + epsilon), rtol=1e-10
    )
    assert np.all(np.isfinite(result.low_rank))
    assert result.svd_decompositions == 1 + len(result.history)
    assert result.lookahead_svd_decompositions == 0


def test_inverse_weight_parameters_transform_consistently_with_input_units():
    matrix = _rotated_matrix((9, 7), [4.0, 2.0, 1.0, 0.5, 0.2, 0.1, 0.05], seed=19)
    options = {
        "weight_constant": 0.2,
        "weight_epsilon": 0.1,
        "max_iterations": 12,
    }
    reference = weighted_ialm(matrix, **options)

    for gain in (1e-3, 10.0):
        scaled = weighted_ialm(
            gain * matrix,
            weight_constant=gain * options["weight_constant"],
            weight_epsilon=gain * options["weight_epsilon"],
            max_iterations=options["max_iterations"],
            dual_tolerance=1e-5 / gain,
        )
        np.testing.assert_allclose(
            scaled.low_rank / gain, reference.low_rank, rtol=1e-11, atol=1e-13
        )
        np.testing.assert_allclose(scaled.sparse / gain, reference.sparse, rtol=1e-11, atol=1e-13)
        assert scaled.stop_reason == reference.stop_reason
        assert len(scaled.history) == len(reference.history)


def test_paper_sized_c_can_select_the_all_sparse_split_on_unit_scale_rank_one_input():
    matrix = np.ones((8, 8)) / 8.0
    result = weighted_ialm(matrix, weight_constant=8.0, weight_epsilon=1e-6, max_iterations=50)

    assert result.stop_reason == "converged"
    np.testing.assert_array_equal(result.low_rank, np.zeros_like(matrix))
    np.testing.assert_allclose(result.sparse, matrix, rtol=0, atol=1e-14)
    assert result.history[-1].rank == 0
    assert result.history[-1].sparse_nnz == matrix.size
    assert result.history[-1].primal_residual == 0.0
    assert result.svd_decompositions == (
        1 + len(result.history) + result.lookahead_svd_decompositions
    )


def test_fixed_weights_are_preserved_and_diagnostics_are_consistent():
    rng = np.random.default_rng(43)
    low_rank = rng.normal(size=(24, 2)) @ rng.normal(size=(2, 30))
    sparse = np.zeros_like(low_rank)
    support = rng.choice(sparse.size, 30, replace=False)
    sparse.flat[support] = rng.choice([-6.0, 6.0], size=30)
    matrix = low_rank + sparse
    weights = np.ones(24)
    result = weighted_ialm(matrix, weights=weights, rho=1.6, max_iterations=800)
    assert result.converged and result.stop_reason == "converged"
    np.testing.assert_array_equal(result.weights, weights)
    assert result.weight_constant is None and result.weight_epsilon is None
    assert result.weighting == "fixed"
    last = result.history[-1]
    assert last.rank == 2 and last.sparse_nnz == support.size
    assert last.weights == tuple(weights)
    assert last.primal_residual == pytest.approx(
        np.linalg.norm(matrix - result.low_rank - result.sparse) / np.linalg.norm(matrix)
    )
    previous = weighted_ialm(
        matrix, weights=weights, rho=1.6, max_iterations=len(result.history) - 1
    )
    assert last.dual_residual == pytest.approx(
        last.mu * np.linalg.norm(result.sparse - previous.sparse) / np.linalg.norm(matrix)
    )
    spectrum = np.linalg.svd(result.low_rank, compute_uv=False)
    assert last.weighted_nuclear_norm == pytest.approx(weights @ spectrum, abs=1e-9)
    assert last.weighted_nuclear_norm > 0 and last.sparse_l1_norm > 0
    assert all(
        np.isfinite(step.primal_residual)
        and np.isfinite(step.dual_residual)
        and np.isfinite(step.weighted_nuclear_norm)
        for step in result.history
    )


def test_nonunit_fixed_weights_are_frozen_and_reported_each_sweep():
    matrix = np.ones((6, 6)) + 4 * np.eye(6)
    weights = np.array([0.5, 1.0, 1.0, 1.0, 1.0, 2.0])
    result = weighted_ialm(matrix, weights=weights, mu=0.5, max_iterations=2)
    assert len(result.history) == 2
    for step in result.history:
        assert step.weights == tuple(weights)
        assert step.rank <= 6 and step.sparse_nnz <= matrix.size
        assert np.isfinite(step.weighted_nuclear_norm)
    np.testing.assert_array_equal(result.weights, weights)
    assert result.stop_reason == "max_iterations"


def test_diagnostics_tolerate_python_scalar_returns(monkeypatch):
    # NumPy 2.2 returns a Python int from np.count_nonzero, while 2.5 returns a
    # NumPy scalar. The driver must not depend on the scalar having .item().
    real_count_nonzero = np.count_nonzero

    def python_int_count(*args, **kwargs):
        return int(real_count_nonzero(*args, **kwargs))

    monkeypatch.setattr(np, "count_nonzero", python_int_count)
    result = weighted_ialm(np.eye(3), weights=np.ones(3), max_iterations=2)
    assert type(result.history[0].rank) is int
    assert type(result.history[0].sparse_nnz) is int
    assert np.isfinite(result.history[0].weighted_nuclear_norm)
    assert result.history[0].weighted_nuclear_norm > 0


def test_inverse_weight_convergence_requires_a_settled_next_sweep():
    # On sweep 3 both residuals are zero with weight 0.75, but the refreshed
    # weight 0.875 changes the low-rank iterate from 1 to 0.75. Reporting
    # convergence there would certify an un-settled point.
    result = weighted_ialm([[1.0]], weight_constant=1.3125, weight_epsilon=0.5, mu=0.5, rho=1.0)
    assert result.converged and result.stop_reason == "converged"
    assert result.low_rank[0, 0] == pytest.approx(0.0, abs=1e-12)
    assert result.sparse[0, 0] == pytest.approx(1.0, abs=1e-12)
    # The returned weights are the fixed point implied by the returned L.
    spectrum = np.linalg.svd(result.low_rank, compute_uv=False)
    np.testing.assert_allclose(result.weights, 1.3125 / (spectrum + 0.5), rtol=1e-12)
    assert len(result.history) > 3


def test_zero_input_overflowing_initial_weight_raises():
    with pytest.raises(FloatingPointError, match="float64 range"):
        weighted_ialm(np.zeros((1, 1)), weight_constant=1e300, weight_epsilon=1e-10)


def test_zero_input_returns_independent_zero_arrays_without_iteration():
    matrix = np.zeros((5, 3), dtype=np.float32)
    weights = np.array([1.0, 2.0, 3.0], dtype=np.float32)
    fixed = weighted_ialm(matrix, weights=weights)
    assert fixed.converged and fixed.stop_reason == "zero_input" and not fixed.history
    for output in (fixed.low_rank, fixed.sparse, fixed.dual):
        assert output.dtype == np.float64
        np.testing.assert_array_equal(output, matrix)
    np.testing.assert_array_equal(fixed.weights, weights)
    assert not np.shares_memory(fixed.sparse, fixed.low_rank)
    assert not np.shares_memory(fixed.weights, weights)

    reweighted = weighted_ialm(matrix, weight_constant=4.0, weight_epsilon=0.5)
    np.testing.assert_array_equal(reweighted.weights, np.full(3, 8.0))
    assert reweighted.stop_reason == "zero_input" and not reweighted.history


def test_inputs_are_not_mutated_and_outputs_are_finite():
    matrix = _rotated_matrix((5, 4), [4.0, 2.0, 1.0, 0.5], seed=31)
    weights = np.array([0.5, 1.0, 1.5, 2.0])
    matrix_copy, weights_copy = matrix.copy(), weights.copy()
    matrix.setflags(write=False)
    weights.setflags(write=False)
    result = weighted_ialm(matrix, weights=weights, max_iterations=3)
    np.testing.assert_array_equal(np.asarray(matrix), matrix_copy)
    np.testing.assert_array_equal(np.asarray(weights), weights_copy)
    for output in (result.low_rank, result.sparse, result.dual, result.weights):
        assert np.isfinite(output).all()


@pytest.mark.parametrize(
    "weights",
    [
        [1.0, 1.0],
        [[1.0, 1.0, 1.0]],
        1.0,
        [1.0, -1.0, 1.0],
        [1.0, np.nan, 1.0],
        [1.0, np.inf, 1.0],
        [2.0, 1.0, 1.0],
    ],
)
def test_invalid_weights_are_rejected_by_svt_and_ialm(weights):
    matrix = np.eye(3)
    with pytest.raises(ValueError, match="weights"):
        weighted_svt(matrix, 1.0, weights)
    with pytest.raises(ValueError, match="weights"):
        weighted_ialm(matrix, weights=weights)


@pytest.mark.parametrize("weights", [[True, True, True], np.array([True, True, True])])
def test_nonreal_weights_are_rejected(weights):
    with pytest.raises(TypeError, match="weights"):
        weighted_svt(np.eye(3), 1.0, weights)


@pytest.mark.parametrize(
    "options, error",
    [
        ({"weight_constant": 1.0}, ValueError),
        ({"weight_epsilon": 1.0}, ValueError),
        ({"weight_constant": 0.0, "weight_epsilon": 1.0}, ValueError),
        ({"weight_constant": 1.0, "weight_epsilon": 0.0}, ValueError),
        ({"weight_constant": np.nan, "weight_epsilon": 1.0}, ValueError),
        ({"weight_constant": 1.0, "weight_epsilon": np.inf}, ValueError),
        ({"weights": [1.0, 1.0, 1.0], "weight_constant": 1.0}, ValueError),
        ({"weights": [1.0, 1.0, 1.0], "weight_epsilon": 1.0}, ValueError),
    ],
)
def test_invalid_reweighting_parameters_are_rejected(options, error):
    with pytest.raises(error):
        weighted_ialm(np.eye(3), **options)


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
def test_invalid_solver_parameters_are_rejected_even_on_silence(options, error):
    with pytest.raises(error):
        weighted_ialm(np.zeros((3, 2)), weights=np.ones(2), **options)


@pytest.mark.parametrize("matrix", [[], np.ones(3), np.zeros((0, 2)), [[np.nan]], [[np.inf]]])
def test_invalid_matrix_is_rejected(matrix):
    with pytest.raises(ValueError):
        weighted_ialm(matrix, weights=[1.0])


@pytest.mark.parametrize("threshold", [-1], ids=["negative"])
def test_invalid_svt_threshold(threshold):
    with pytest.raises(ValueError, match="threshold"):
        weighted_svt(np.eye(2), threshold, [1.0, 1.0])


@pytest.mark.parametrize("seed", [43, 44])
def test_inverse_reweighting_recovers_low_rank_and_sparse_components(seed):
    rng = np.random.default_rng(seed)

    low_rank = rng.normal(size=(24, 2)) @ rng.normal(size=(2, 30))

    sparse = np.zeros_like(low_rank)
    support = rng.choice(sparse.size, 30, replace=False)
    sparse.flat[support] = rng.choice([-6.0, 6.0], size=30)

    matrix = low_rank + sparse

    scale = np.linalg.norm(matrix)
    matrix = matrix / scale
    low_rank = low_rank / scale
    sparse = sparse / scale

    result = weighted_ialm(
        matrix,
        weight_constant=0.1,
        weight_epsilon=0.01,
        max_iterations=800,
    )

    assert result.converged
    assert result.stop_reason == "converged"

    low_rank_error = np.linalg.norm(result.low_rank - low_rank) / np.linalg.norm(low_rank)
    sparse_error = np.linalg.norm(result.sparse - sparse) / np.linalg.norm(sparse)

    assert low_rank_error < 1e-4
    assert sparse_error < 1e-4

    last = result.history[-1]

    assert last.rank == 2
    assert last.sparse_nnz == support.size
    assert last.primal_residual < 1e-7
    assert last.dual_residual < 1e-5

    assert result.lookahead_svd_decompositions >= 1
    assert result.svd_decompositions == (
        1 + len(result.history) + result.lookahead_svd_decompositions
    )

    assert np.all(np.isfinite(result.weights))
    assert not np.allclose(result.weights, 1.0)
