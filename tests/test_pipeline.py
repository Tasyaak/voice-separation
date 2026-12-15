import numpy as np
import pytest

from voice_separation.pipeline import PipelineConfig, separate
from voice_separation.stft import STFTConfig, istft, relative_error

SMALL_STFT = STFTConfig(sample_rate=8000, n_fft=64, hop_length=16)


def test_pipeline_runs_end_to_end_and_restores_component_scale():
    audio = np.random.default_rng(42).standard_normal(256)
    config = PipelineConfig(stft=SMALL_STFT, max_iterations=2)

    result = separate(audio, config=config)

    assert result.vocals.shape == result.accompaniment.shape == audio.shape
    assert np.isfinite(result.vocals).all()
    assert np.isfinite(result.accompaniment).all()
    assert result.spectrogram.config == SMALL_STFT
    assert result.scaling_factor == pytest.approx(
        np.linalg.norm(result.spectrogram.magnitude)
    )
    np.testing.assert_allclose(
        result.low_rank,
        result.rpca_result.low_rank * result.scaling_factor,
    )
    np.testing.assert_allclose(
        result.sparse,
        result.rpca_result.sparse * result.scaling_factor,
    )
    assert result.stop_reason == result.rpca_result.stop_reason
    assert result.converged == result.rpca_result.converged
    assert result.diagnostics["iterations"] == len(result.rpca_result.history)
    assert result.masks.vocal.shape == result.spectrogram.complex.shape
    assert relative_error(result.vocals + result.accompaniment, audio) < 1e-12


def test_zero_input_skips_scaling_and_reports_zero_input():
    audio = np.zeros(256)

    result = separate(audio, config=PipelineConfig(stft=SMALL_STFT))

    assert result.scaling_factor == 0.0
    assert result.stop_reason == "zero_input"
    assert result.converged
    assert not result.rpca_result.history
    np.testing.assert_array_equal(result.vocals, audio)
    np.testing.assert_array_equal(result.accompaniment, audio)


def test_partial_backend_is_passed_to_the_solver():
    audio = np.random.default_rng(7).standard_normal(256)
    config = PipelineConfig(stft=SMALL_STFT, max_iterations=1, svd_backend="partial", target_rank=1)

    result = separate(audio, config=config)

    assert result.config.svd_backend == "partial"
    assert result.rpca_result.svt_history


@pytest.mark.parametrize(
    "kwargs",
    [
        {"svd_backend": "full", "target_rank": 1},
        {"svd_backend": "partial"},
        {"svd_backend": "randomized"},
    ],
)
def test_invalid_backend_settings_are_rejected(kwargs):
    with pytest.raises(ValueError):
        PipelineConfig(**kwargs)


def test_multichannel_input_is_downmixed_before_stft():
    audio = np.random.default_rng(8).standard_normal((256, 2))

    result = separate(audio, config=PipelineConfig(stft=SMALL_STFT, max_iterations=1))
    expected_mono = audio.mean(axis=1)
    reconstructed_mixture = istft(
        result.spectrogram.complex,
        result.spectrogram.length,
        result.spectrogram.config,
    )

    assert result.vocals.shape == expected_mono.shape
    assert relative_error(reconstructed_mixture, expected_mono) < 1e-12
