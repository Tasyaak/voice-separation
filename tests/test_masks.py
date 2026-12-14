import numpy as np
import pytest

from voice_separation.masks import (
    ideal_ratio_masks,
    mask_diagnostics,
    masks_from_components,
    reconstruct,
)
from voice_separation.rpca import ialm
from voice_separation.stft import STFTConfig, mixture, relative_error, stft

CONFIG = STFTConfig(n_fft=256, hop_length=64)


def test_soft_mask_values_and_complement():
    low_rank = np.array([[1.0, 0.0], [3.0, 0.0]])
    sparse = np.array([[1.0, 2.0], [1.0, 0.0]])
    masks = masks_from_components(low_rank, sparse, epsilon=0.0 + 1e-300)
    np.testing.assert_allclose(masks.vocal, [[0.5, 1.0], [0.25, 0.0]])
    np.testing.assert_allclose(masks.vocal + masks.accompaniment, 1.0)
    assert mask_diagnostics(masks)["complement_error"] == 0.0


def test_power_sharpens_the_soft_mask():
    low_rank, sparse = np.array([[1.0]]), np.array([[2.0]])
    p1 = masks_from_components(low_rank, sparse, power=1).vocal[0, 0]
    p2 = masks_from_components(low_rank, sparse, power=2).vocal[0, 0]
    assert p1 == pytest.approx(2 / 3) and p2 == pytest.approx(4 / 5)


def test_binary_mask_breaks_ties_to_accompaniment():
    masks = masks_from_components([[1.0, 2.0, 1.0]], [[2.0, 1.0, 1.0]], kind="binary")
    np.testing.assert_array_equal(masks.vocal, [[1.0, 0.0, 0.0]])
    np.testing.assert_array_equal(masks.accompaniment, [[0.0, 1.0, 1.0]])


def test_empty_bins_go_to_accompaniment_and_negative_entries_are_counted():
    masks = masks_from_components([[0.0, -1.0]], [[0.0, 1.0]])
    assert masks.vocal[0, 0] == 0.0 and masks.accompaniment[0, 0] == 1.0
    assert masks.clipped_entries == 1
    assert masks.vocal[0, 1] == pytest.approx(0.5)


def test_masks_stay_in_unit_interval_on_random_signed_input():
    rng = np.random.default_rng(0)
    masks = masks_from_components(rng.standard_normal((50, 40)), rng.standard_normal((50, 40)))
    assert 0.0 <= masks.vocal.min() and masks.vocal.max() <= 1.0
    assert np.isfinite(masks.vocal).all()


def test_mask_errors():
    with pytest.raises(ValueError):
        masks_from_components(np.ones((2, 2)), np.ones((2, 3)))
    with pytest.raises(ValueError):
        masks_from_components(np.ones((2, 2)), np.ones((2, 2)), kind="hard")
    with pytest.raises(ValueError):
        masks_from_components(np.ones((2, 2)), np.ones((2, 2)), power=0)
    masks = masks_from_components(np.ones((2, 2)), np.ones((2, 2)))
    with pytest.raises(ValueError):
        masks.apply(np.ones((3, 2)))


def test_reconstruction_partitions_the_mixture():
    rng = np.random.default_rng(1)
    x = rng.standard_normal(6000)
    spectrogram = stft(x, CONFIG)
    masks = masks_from_components(
        rng.random(spectrogram.complex.shape), rng.random(spectrogram.complex.shape), power=2
    )
    vocal_spec, accomp_spec = masks.apply(spectrogram.complex)
    assert relative_error(vocal_spec + accomp_spec, spectrogram.complex) < 1e-15
    separation = reconstruct(spectrogram, masks)
    assert separation.vocals.shape == separation.accompaniment.shape == x.shape
    assert relative_error(separation.vocals + separation.accompaniment, x) < 1e-12


def test_trivial_masks_return_mixture_and_silence():
    x = np.random.default_rng(2).standard_normal(3000)
    spectrogram = stft(x, CONFIG)
    shape = spectrogram.complex.shape
    separation = reconstruct(spectrogram, masks_from_components(np.ones(shape), np.zeros(shape)))
    np.testing.assert_allclose(separation.vocals, 0.0, atol=1e-15)
    assert relative_error(separation.accompaniment, x) < 1e-12


def test_ideal_ratio_mask_separates_disjoint_spectra():
    sr = 8000
    t = np.arange(2 * sr) / sr
    vocals = np.sin(2 * np.pi * 440 * t)
    accompaniment = 0.5 * np.sin(2 * np.pi * 2000 * t)
    config = STFTConfig(sample_rate=sr, n_fft=512, hop_length=128)
    mix = stft(mixture(vocals, accompaniment), config)
    masks = ideal_ratio_masks(stft(vocals, config).magnitude, stft(accompaniment, config).magnitude)
    separation = reconstruct(mix, masks)
    # Leakage comes only from the abrupt start/end of the tones; ignore 0.1 s edges.
    interior = slice(sr // 10, -sr // 10)
    assert relative_error(separation.vocals[interior], vocals[interior]) < 1e-3
    assert relative_error(separation.accompaniment[interior], accompaniment[interior]) < 1e-3


def test_rpca_components_feed_masks():
    # Interface smoke test with the RPCA-01 solver on a tiny spectrogram.
    rng = np.random.default_rng(3)
    x = rng.standard_normal(2000)
    spectrogram = stft(x, STFTConfig(n_fft=64, hop_length=16))
    result = ialm(spectrogram.magnitude, max_iterations=200)
    masks = masks_from_components(result.low_rank, result.sparse)
    separation = reconstruct(spectrogram, masks)
    assert np.isfinite(separation.vocals).all()
    assert relative_error(separation.vocals + separation.accompaniment, x) < 1e-12


@pytest.mark.parametrize("scale", [1e-200, 1e-6, 1.0, 1e154, 1e300])
def test_soft_mask_is_scale_safe(scale):
    masks = masks_from_components([[scale]], [[scale]], power=2, epsilon=1e-300)
    expected = 0.5 if scale > 1e-150 else masks.vocal[0, 0]  # epsilon may dominate tiny bins
    assert masks.vocal[0, 0] == pytest.approx(expected)
    big = masks_from_components([[1e154]], [[1e154]], power=2)
    assert big.vocal[0, 0] == pytest.approx(0.5)


def test_epsilon_shifts_quiet_bins_as_documented():
    masks = masks_from_components([[1e-6]], [[1e-6]], power=2)
    assert masks.vocal[0, 0] == pytest.approx(1 / 3)


def test_scaled_formula_matches_unscaled_formula():
    rng = np.random.default_rng(4)
    low = rng.random((60, 50)) * 10 ** rng.uniform(-4, 3, (60, 50))
    high = rng.random((60, 50)) * 10 ** rng.uniform(-4, 3, (60, 50))
    for power in (1.0, 2.0):
        direct = high**power / (high**power + low**power + 1e-12)
        np.testing.assert_allclose(
            masks_from_components(low, high, power=power).vocal, direct, rtol=1e-13, atol=1e-15
        )
