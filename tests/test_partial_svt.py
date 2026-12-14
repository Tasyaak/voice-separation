import numpy as np
import pytest
from scipy.sparse.linalg import ArpackNoConvergence

from voice_separation import svd
from voice_separation.rpca import ialm


@pytest.mark.parametrize("shape", [(12, 21), (21, 12)])
def test_rotated_spectrum_separates_truncation_and_shrinkage(shape):
    rng = np.random.default_rng(24)
    u, _ = np.linalg.qr(rng.normal(size=(shape[0], 7)))
    v, _ = np.linalg.qr(rng.normal(size=(shape[1], 7)))
    sigma = np.array([10, 7, 4, 3, 0.5, 0.3, 0.1])
    a = (u * sigma) @ v.T
    a.setflags(write=False)
    for cap, coverage in [(3, "insufficient"), (4, "estimated_covered")]:
        result = svd.partial_svt(a, 1, target_rank=cap)
        info = result.diagnostics
        assert (info.method, info.coverage) == ("arpack", coverage)
        assert info.guard == pytest.approx(sigma[cap])
        assert max(info.relative_triplet_residual, info.orthogonality_error) < 1e-12
        np.testing.assert_allclose(result.singular_values, sigma[:cap] - 1)
        np.testing.assert_allclose(
            result.matrix, (u[:, :cap] * (sigma[:cap] - 1)) @ v[:, :cap].T, rtol=0, atol=2e-13
        )
        error = np.linalg.norm(result.matrix - svd.full_svt(a, 1).matrix)
        assert error == pytest.approx(2.0 if cap == 3 else 0.0, abs=2e-13)


@pytest.mark.parametrize("gain", [1e-200, 1.0, 1e200])
def test_guard_band_in_input_units_and_shrunk_values(gain):
    a = gain * np.diag([5, 3, 1, 0.6, 0.2, 0.1])
    result = svd.partial_svt(a, gain, target_rank=2)
    info = result.diagnostics
    assert info.coverage == "uncertain"
    assert abs(info.guard - gain) <= info.margin
    np.testing.assert_allclose(result.singular_values / gain, [4, 2])
    np.testing.assert_allclose(result.matrix / gain, np.diag([4, 2, 0, 0, 0, 0]), atol=5e-14)


def test_zero_rank_deficient_and_complete_budget():
    for threshold in [0, 3]:
        z = svd.partial_svt(np.zeros((4, 7)), threshold, target_rank=1)
        assert (z.diagnostics.method, z.diagnostics.coverage) == ("zero", "complete")
        assert z.singular_values.size == 0
        assert not np.any(z.matrix)
    rank_one = np.ones((8, 9))
    result = svd.partial_svt(rank_one, 2, target_rank=3)
    assert result.diagnostics.coverage in ("estimated_covered", "complete")
    np.testing.assert_allclose(result.matrix, svd.full_svt(rank_one, 2).matrix)
    a = np.array([[1, -2, 3]])
    exact = svd.partial_svt(a, 0, target_rank=1)
    assert (exact.diagnostics.method, exact.diagnostics.guard) == ("dense_boundary", None)
    np.testing.assert_allclose(exact.matrix, a)
    capped = svd.partial_svt(np.eye(3), 0, target_rank=2)
    assert (capped.diagnostics.method, capped.diagnostics.coverage) == (
        "dense_boundary",
        "insufficient",
    )
    assert capped.singular_values.size == 2
    discarded = svd.partial_svt(rank_one, 10, target_rank=2)
    assert discarded.singular_values.size == 0
    np.testing.assert_array_equal(discarded.matrix, np.zeros_like(rank_one))


@pytest.mark.parametrize("failure", ["arpack", "wrong_vectors", "short", "nonfinite"])
def test_dense_retry_preserves_cap_and_records_reason(monkeypatch, failure):
    a = np.diag([9.0, 6.0, 4.0, 3.0, 2.0, 1.0])

    def broken(array, *, k, **kwargs):
        if failure == "arpack":
            raise ArpackNoConvergence("forced for test", np.empty(0), np.empty((6, 0)))
        if failure == "short":
            k -= 1
        values = np.full(k, np.nan if failure == "nonfinite" else 1.0)
        return np.eye(6, k), values, np.eye(k, 6)

    monkeypatch.setattr(svd, "svds", broken)
    result = svd.partial_svt(a, 2.5, target_rank=2)
    assert result.diagnostics.method == "dense_retry"
    assert result.diagnostics.retry_reason and result.diagnostics.coverage == "insufficient"
    np.testing.assert_allclose(result.matrix, np.diag([6.5, 3.5, 0, 0, 0, 0]))


@pytest.mark.parametrize(
    "rank, error", [(0, ValueError), (4, ValueError), (1.0, TypeError), (True, TypeError)]
)
def test_invalid_rank_even_on_silence(rank, error):
    with pytest.raises(error, match="target_rank"):
        svd.partial_svt(np.zeros((4, 3)), 1, target_rank=rank)
    with pytest.raises(error, match="target_rank"):
        ialm(np.zeros((4, 3)), svd_backend="partial", target_rank=rank)


@pytest.mark.parametrize(
    "options",
    [
        {"svd_backend": "partial"},
        {"svd_backend": "unknown"},
        {"svd_backend": "full", "target_rank": 1},
    ],
)
def test_ialm_rejects_ambiguous_backend_configuration(options):
    with pytest.raises(ValueError):
        ialm(np.zeros((2, 3)), **options)


def test_ialm_default_reference_and_inexact_stopping():
    a = np.zeros((16, 16))
    a[:8, :8], a[8:, 8:] = 4, 0.5
    reference = ialm(a)
    assert not reference.svt_history
    good = ialm(a, svd_backend="partial", target_rank=2)
    assert good.converged and len(good.svt_history) == len(reference.history)
    np.testing.assert_array_equal([h.mu for h in good.history], [h.mu for h in reference.history])
    np.testing.assert_allclose(good.low_rank, reference.low_rank, atol=2e-13)
    bad = ialm(a, svd_backend="partial", target_rank=1)
    assert bad.stop_reason == "inexact_svt" and not bad.converged
    assert bad.history[-1].primal_residual < 1e-7 and bad.history[-1].dual_residual < 1e-5
    assert any(h.coverage == "insufficient" for h in bad.svt_history)
    assert np.linalg.norm(bad.low_rank - a) > 3.9


def test_dense_retry_failure_reports_both_errors(monkeypatch):
    def arpack_fails(*args, **kwargs):
        raise ArpackNoConvergence("forced iteration limit", np.empty(0), np.empty((6, 0)))

    def dense_fails(*args, **kwargs):
        raise np.linalg.LinAlgError("forced dense failure")

    monkeypatch.setattr(svd, "svds", arpack_fails)
    monkeypatch.setattr(np.linalg, "svd", dense_fails)
    with pytest.raises(np.linalg.LinAlgError, match="forced dense failure") as error:
        svd.partial_svt(np.eye(6), 1, target_rank=2)
    assert "forced iteration limit" in error.value.__notes__[0]


def test_uncertain_guard_qualifies_residual_stop():
    # lambda >= 1 makes Y0=M/||M||2. With mu=1, the first input has
    # spectrum (4,1,0,0,0) for spectrum(M)=(3,3/4,0,0,0).
    a = np.diag([3.0, 0.75, 0.0, 0.0, 0.0])
    first = ialm(
        a,
        svd_backend="partial",
        target_rank=1,
        mu=1.0,
        lambda_scale=np.sqrt(5),
        tolerance=1.0,
        dual_tolerance=1.0,
    )
    assert first.svt_history[0].coverage == "uncertain"
    assert first.stop_reason == "unverified_svt" and not first.converged


@pytest.mark.parametrize("cap", [8, 10, 11])
def test_ten_equal_leading_values(cap):
    a = np.diag(np.r_[np.full(10, 10.0), np.linspace(1.0, 0.1, 14)])
    result = svd.partial_svt(a, 2, target_rank=cap)
    error = np.linalg.norm(result.matrix - svd.full_svt(a, 2).matrix)
    # ARPACK can find more directions on a different build. Compare operators
    # and the best achievable error without pinning the Krylov trajectory.
    assert error == pytest.approx(8 * np.sqrt(max(10 - cap, 0)), abs=1e-11)
    assert result.singular_values.size == min(10, cap)
    if cap < 10:
        assert result.diagnostics.coverage == "insufficient"


def test_exact_nonleading_pairs_trigger_capped_dense_retry(monkeypatch):
    a = np.diag(np.r_[np.full(10, 10.0), np.linspace(1.0, 0.1, 14)])

    def skip_one_direction(array, **kwargs):
        indices = [*range(9), 10, 11]
        basis = np.eye(24)[:, indices]
        return basis, array.diagonal()[indices], basis.T

    monkeypatch.setattr(svd, "svds", skip_one_direction)
    result = svd.partial_svt(a, 2, target_rank=10)
    np.testing.assert_array_equal(result.matrix, svd.full_svt(a, 2).matrix)
    assert result.diagnostics.method == "dense_retry"
    assert "leading-subspace energy mismatch" in result.diagnostics.retry_reason


@pytest.mark.parametrize("missed", [False, True])
def test_inconclusive_energy_budget_keeps_partial_result_unverified(monkeypatch, missed):
    a = np.diag([10.0, 3.0 if missed else 0.9, 1.0, *([0.6] * 20)])

    def chosen_pairs(array, **kwargs):
        basis = np.eye(len(array))[:, [0, 2]]
        return basis, array.diagonal()[[0, 2]], basis.T

    monkeypatch.setattr(svd, "svds", chosen_pairs)
    result = svd.partial_svt(a, 2, target_rank=1)
    assert result.diagnostics.method == "arpack"
    assert result.diagnostics.guard < 2 < result.diagnostics.tail_fro_upper
    assert result.diagnostics.coverage == "uncertain"
    error = np.linalg.norm(result.matrix - svd.full_svt(a, 2).matrix)
    assert error == pytest.approx(1 if missed else 0)
