import numpy as np
import pytest

from voice_separation.metrics import evaluate_track, score_difference, si_sdr, summarize


@pytest.fixture
def sources():
    rng = np.random.default_rng(0)
    return rng.standard_normal(8000), rng.standard_normal(8000)


def test_si_sdr_known_values(sources):
    s, n = sources
    n = n - n.mean()
    s = s - s.mean()
    # Make the noise exactly orthogonal to s, then SI-SDR = 10 log10(|s|^2 / |n|^2).
    n -= (n @ s) / (s @ s) * s
    n *= np.linalg.norm(s) / np.linalg.norm(n) / 10  # 20 dB below
    assert si_sdr(s, s + n) == pytest.approx(20.0, abs=1e-9)
    assert si_sdr(s, s) == float("inf")


def test_si_sdr_is_scale_invariant_and_mean_invariant(sources):
    s, n = sources
    estimate = s + 0.3 * n
    base = si_sdr(s, estimate)
    assert si_sdr(s, 7.5 * estimate) == pytest.approx(base)
    assert si_sdr(s, estimate + 3.0) == pytest.approx(base)
    assert si_sdr(s, -estimate) == pytest.approx(base)  # alpha may be negative
    assert si_sdr(s, s + 0.1 * n) > base


def test_si_sdr_rejects_bad_input(sources):
    s, _ = sources
    with pytest.raises(ValueError):
        si_sdr(s, s[:-1])
    with pytest.raises(ValueError):
        si_sdr(np.zeros((2, 2)), np.zeros((2, 2)))


def test_evaluate_track_oracle_and_mixture(sources):
    vocals, accompaniment = sources
    x = vocals + accompaniment
    refs = {"vocals": vocals, "accompaniment": accompaniment}
    perfect = evaluate_track(refs, refs, x)
    assert perfect["vocals"]["si_sdr"] == float("inf")
    identity = evaluate_track(refs, {"vocals": x, "accompaniment": x}, x)
    for name in ("vocals", "accompaniment"):
        assert identity[name]["si_sdr_improvement"] == pytest.approx(0.0)
    # Equal-power independent sources: the mixture is close to 0 dB SI-SDR.
    assert abs(identity["vocals"]["si_sdr"]) < 0.5


def test_evaluate_track_with_bss_eval(sources):
    pytest.importorskip("mir_eval")
    vocals, accompaniment = sources
    x = vocals + accompaniment
    refs = {"vocals": vocals, "accompaniment": accompaniment}
    noisy = {"vocals": vocals + 0.1 * accompaniment, "accompaniment": accompaniment + 0.1 * vocals}
    scores = evaluate_track(refs, noisy, x, bss=True)
    for name in ("vocals", "accompaniment"):
        assert {"sdr", "sir", "sar", "nsdr"} <= scores[name].keys()
        assert scores[name]["nsdr"] > 0


def test_summarize_median_ci_and_weighted_mean():
    values = np.array([1.0, 2.0, 3.0, 4.0, 100.0])
    summary = summarize(values, weights=[1, 1, 1, 1, 0], resamples=500, seed=1)
    assert summary.count == 5
    assert summary.median == 3.0 and summary.mean == pytest.approx(22.0)
    assert summary.weighted_mean == pytest.approx(2.5)
    assert summary.median_ci_low <= summary.median <= summary.median_ci_high
    again = summarize(values, weights=[1, 1, 1, 1, 0], resamples=500, seed=1)
    assert again == summary


def test_summarize_rejects_bad_input():
    with pytest.raises(ValueError):
        summarize([])
    with pytest.raises(ValueError):
        summarize([1.0, np.nan])
    with pytest.raises(ValueError):
        summarize([1.0, 2.0], weights=[1.0])
    with pytest.raises(ValueError):
        summarize([1.0, 2.0], confidence=1.0)


R = np.array([1.0, -1.0, 1.0, -1.0])
A = np.array([1.0, 1.0, -1.0, -1.0])


def test_si_sdr_degenerate_cases_follow_the_policy():
    assert np.isnan(si_sdr(R, np.zeros(4)))  # silent estimate: 0/0, not recovery
    assert np.isnan(si_sdr(np.zeros(4), R))  # silent reference
    assert np.isnan(si_sdr(np.full(3, 0.1), np.full(3, 0.1)))  # constant reference
    assert np.isnan(si_sdr(R, np.full(4, 5.0)))  # constant estimate is silent once centred
    assert si_sdr(R, A) == float("-inf")  # nonzero orthogonal estimate
    assert si_sdr(R, 3.0 * R) == float("inf")  # nonzero exact projection
    assert si_sdr(R, A, zero_mean=False) == float("-inf")
    assert si_sdr(np.full(4, 2.0), np.full(4, 2.0), zero_mean=False) == float("inf")


@pytest.mark.parametrize("scale", [1e-150, 1e-6, 1.0, 1e6, 1e150])
def test_constant_detection_is_scale_invariant(scale):
    rng = np.random.default_rng(5)
    x = rng.standard_normal(1000)
    assert np.isnan(si_sdr(np.full(1000, 0.1 * scale), np.full(1000, 0.1 * scale)))
    assert si_sdr(scale * x, scale * (x + 0.1 * rng.standard_normal(1000))) > 15


def test_score_difference_policy():
    inf = float("inf")
    assert np.isnan(score_difference(inf, inf))
    assert np.isnan(score_difference(-inf, -inf))
    assert np.isnan(score_difference(float("nan"), 1.0))
    assert score_difference(inf, 2.0) == inf
    assert score_difference(1.0, -inf) == inf
    assert score_difference(3.0, 1.0) == 2.0


def test_silent_estimate_is_undefined_through_evaluation_and_summary():
    x = R + A
    scores = evaluate_track(
        {"vocals": R, "accompaniment": A}, {"vocals": np.zeros(4), "accompaniment": x}, x
    )
    assert np.isnan(scores["vocals"]["si_sdr"])
    assert np.isnan(scores["vocals"]["si_sdr_improvement"])
    values = [scores["vocals"]["si_sdr"], 4.0, 6.0]
    with pytest.raises(ValueError, match="undefined"):
        summarize(values)
    summary = summarize(values, undefined="omit", resamples=100)
    assert summary.count == 2 and summary.undefined == 1 and summary.median == 5.0


def test_summary_keeps_infinite_scores():
    summary = summarize([1.0, 2.0, float("inf")], resamples=100)
    assert summary.infinite == 1 and summary.median == 2.0 and summary.mean == float("inf")
    with pytest.raises(ValueError):
        summarize([float("nan")], undefined="omit")
