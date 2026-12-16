import numpy as np
import pytest

from voice_separation.rpca import ialm
from voice_separation.svd import full_svt, randomized_svd, randomized_svt


@pytest.mark.parametrize("shape", [(32, 48), (48, 32)])
def test_rectangular_svd_diagnostics_match_direct_measurements(shape):
    rng = np.random.default_rng(52)
    a = rng.normal(size=shape)
    u, s, vt, info = randomized_svd(a, target_rank=7, oversampling=3, power_iterations=2)
    assert (u.shape, s.shape, vt.shape) == ((shape[0], 7), (7,), (7, shape[1]))
    assert np.all(np.diff(s) <= 0)
    norm = np.linalg.norm
    assert info.sketch_size == 10
    assert info.orthogonality_error < 1e-13
    assert info.relative_approximation_error == pytest.approx(norm(a - (u * s) @ vt) / norm(a))
    assert info.relative_triplet_residual == pytest.approx(
        max(norm(a @ vt.T - u * s), norm(a.T @ u - vt.T * s)) / norm(a)
    )
    assert info.guard <= np.linalg.svd(a, compute_uv=False)[7] + 1e-12


def test_power_iterations_and_explicit_stream():
    a = np.diag(np.geomspace(10, 0.1, 64))
    options = {"target_rank": 6, "oversampling": 2}
    rng = np.random.default_rng(5)
    rough = randomized_svt(a, 1, **options, power_iterations=0, random_state=rng)
    replay = randomized_svt(a, 1, **options, power_iterations=0, random_state=5)
    np.testing.assert_array_equal(rough.matrix, replay.matrix)
    again = randomized_svt(a, 1, **options, power_iterations=0, random_state=rng)
    assert not np.allclose(rough.matrix, again.matrix)
    refined = randomized_svt(a, 1, **options, power_iterations=2, random_state=5)
    assert (
        refined.diagnostics.relative_approximation_error
        < rough.diagnostics.relative_approximation_error
    )
    assert (
        refined.diagnostics.relative_triplet_residual < rough.diagnostics.relative_triplet_residual
    )


@pytest.mark.parametrize("gain", [1e-180, 1.0, 1e180])
def test_rank_deficient_repeated_spectrum(gain):
    a = np.diag(np.r_[np.full(10, 10.0), np.zeros(14)])
    for cap, coverage in [(8, "insufficient"), (10, "estimated_covered")]:
        step = randomized_svt(gain * a, 2 * gain, target_rank=cap, oversampling=4)
        assert step.diagnostics.coverage == coverage
        assert step.diagnostics.prox_accuracy_verified == (cap == 10)
        assert len(step.singular_values) == cap
        error = np.linalg.norm(step.matrix / gain - full_svt(a, 2).matrix)
        assert error == pytest.approx(8 * np.sqrt(10 - cap), abs=1e-12)


def test_exact_nonleading_sketch_cannot_pass_with_a_small_guard():
    class MissLeading(np.random.Generator):
        def standard_normal(self, size):
            return np.eye(size[0])[:, 1 : size[1] + 1]

    a = np.diag([9.0, 4, 0.3, 0.2, 0.1])
    step = randomized_svt(
        a, 2, target_rank=1, oversampling=1, random_state=MissLeading(np.random.PCG64(0))
    )
    info = step.diagnostics
    assert info.guard == pytest.approx(0.3)
    assert info.relative_triplet_residual < 1e-14
    assert info.omitted_upper >= 9
    assert info.coverage == "uncertain" and not info.prox_accuracy_verified
    assert np.linalg.norm(step.matrix - full_svt(a, 2).matrix) >= 7


def test_covered_count_with_inaccurate_vectors_qualifies_outer_stop():
    a = np.diag([10.0, 0.8, 0.6, 0.4, 0.2])
    result = ialm(
        a,
        svd_backend="randomized",
        target_rank=1,
        oversampling=1,
        power_iterations=0,
        mu=0.2,
        max_iterations=1,
        tolerance=100,
        dual_tolerance=100,
    )
    (info,) = result.svt_history
    assert info.coverage == "estimated_covered"
    assert not info.prox_accuracy_verified
    assert result.stop_reason == "unverified_svt" and not result.converged


@pytest.mark.parametrize("shape", [(8, 13), (13, 8), (1, 5)])
def test_boundaries_and_silence(shape):
    a = np.random.default_rng(6).normal(size=shape)
    k = min(shape)
    step = randomized_svt(a, 0.3, target_rank=k)
    assert step.diagnostics.method == "dense_boundary"
    assert step.diagnostics.coverage == "complete" and step.diagnostics.prox_accuracy_verified
    np.testing.assert_allclose(step.matrix, full_svt(a, 0.3).matrix, atol=1e-13)
    u, s, vt, info = randomized_svd(a * 0, target_rank=k)
    np.testing.assert_array_equal((u * s) @ vt, a * 0)
    assert info.method == "zero" and info.relative_approximation_error == 0


def test_no_oversampling_and_threshold_boundary():
    a = np.diag([5, 3, np.nextafter(1.0, 2.0), 0.5, 0.2, 0.1])
    at_cut = randomized_svt(a, 1, target_rank=2)
    assert at_cut.diagnostics.coverage == "uncertain"
    no_guard = randomized_svt(a, 0, target_rank=2, oversampling=0)
    assert no_guard.diagnostics.guard is None and no_guard.diagnostics.coverage == "uncertain"
    all_discarded = randomized_svt(a, 20, target_rank=2, oversampling=0)
    assert all_discarded.diagnostics.prox_accuracy_verified
    assert not np.any(all_discarded.matrix)


def test_solver_replays_seed_and_qualifies_insufficient_stop():
    a = np.random.default_rng(17).normal(size=(12, 16))
    options = {
        "svd_backend": "randomized",
        "target_rank": 2,
        "oversampling": 2,
        "power_iterations": 0,
        "mu": 10,
        "max_iterations": 3,
        "random_state": 42,
    }
    first = ialm(a, **options)
    replay = ialm(a, **options)
    assert len(first.history) == 3 and first.stop_reason == "max_iterations"
    np.testing.assert_array_equal(first.low_rank, replay.low_rank)
    assert first.svt_history == replay.svt_history
    stop = ialm(a, **options, tolerance=10, dual_tolerance=100)
    assert stop.stop_reason == "inexact_svt" and not stop.converged


@pytest.mark.parametrize(
    "option",
    [
        {"oversampling": -1},
        {"power_iterations": False},
        {"random_state": None},
        {"random_state": -1},
        {"target_rank": 9},
        {"power_iterations": 1.5},
    ],
)
def test_bad_randomized_options_rejected_on_silence(option):
    options = {"target_rank": 2, **option}
    for func in (randomized_svd, lambda a, **kw: ialm(a, svd_backend="randomized", **kw)):
        with pytest.raises((TypeError, ValueError)):
            func(np.zeros((4, 8)), **options)
