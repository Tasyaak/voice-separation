# pyright: reportAttributeAccessIssue=false, reportArgumentType=false, reportIndexIssue=false
import json
import runpy
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from voice_separation.pipeline import PipelineConfig, frequency_row_weights, separate
from voice_separation.rpca import ialm
from voice_separation.stft import STFTConfig, istft, relative_error, stft

SMALL_STFT = STFTConfig(sample_rate=8000, n_fft=64, hop_length=16)


def test_pipeline_runs_end_to_end_and_restores_component_scale():
    audio = np.random.default_rng(42).standard_normal(256)
    config = PipelineConfig(stft=SMALL_STFT, max_iterations=2)

    result = separate(audio, config=config)

    assert result.vocals.shape == result.accompaniment.shape == audio.shape
    assert np.isfinite(result.vocals).all()
    assert np.isfinite(result.accompaniment).all()
    assert result.spectrogram.config == SMALL_STFT
    assert result.scaling_factor == pytest.approx(np.linalg.norm(result.spectrogram.magnitude))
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


@pytest.mark.parametrize(
    "solver",
    ["classical", "weighted_fixed", "weighted_reweighted"],
)
def test_zero_input_skips_scaling_and_reports_zero_input(solver):
    audio = np.zeros(256)

    options = {}

    if solver == "weighted_fixed":
        spectrum = stft(audio, SMALL_STFT)
        options["weighted_weights"] = tuple(np.ones(min(spectrum.magnitude.shape)))

    elif solver == "weighted_reweighted":
        options["weight_constant"] = 0.1
        options["weight_epsilon"] = 0.01

    result = separate(
        audio,
        config=PipelineConfig(
            stft=SMALL_STFT,
            solver=solver,
            **options,
        ),
    )

    assert result.scaling_factor == 0.0
    assert result.stop_reason == "zero_input"
    assert result.converged
    assert not result.rpca_result.history

    np.testing.assert_array_equal(result.vocals, audio)
    np.testing.assert_array_equal(result.accompaniment, audio)

    assert result.diagnostics["iterations"] == 0
    assert result.diagnostics["effective_rank"] == 0

    if solver != "classical":
        assert result.diagnostics["svd_decompositions"] == 0
        assert result.diagnostics["lookahead_svd_decompositions"] == 0
        assert result.diagnostics["weighted_history"] == []


def test_partial_backend_is_passed_to_the_solver():
    audio = np.random.default_rng(7).standard_normal(256)
    config = PipelineConfig(stft=SMALL_STFT, max_iterations=1, svd_backend="partial", target_rank=1)

    result = separate(audio, config=config)

    assert result.config.svd_backend == "partial"
    assert result.rpca_result.svt_history


def test_weighted_solver_is_available_through_the_end_to_end_pipeline():
    audio = np.random.default_rng(81).standard_normal(256)
    config = PipelineConfig(
        stft=SMALL_STFT,
        max_iterations=6,
        solver="weighted_reweighted",
        weight_constant=0.01,
        weight_epsilon=0.01,
    )

    result = separate(audio, config=config)

    assert result.rpca_result.weighting == "inverse_singular"
    assert result.diagnostics["solver"] == "weighted_reweighted"
    assert result.diagnostics["weighting"] == "inverse_singular"
    assert len(result.diagnostics["weighted_history"]) == len(result.rpca_result.history)
    assert result.diagnostics["svd_decompositions"] == (
        1 + len(result.rpca_result.history) + result.rpca_result.lookahead_svd_decompositions
    )
    assert result.masks.vocal.shape == result.spectrogram.complex.shape
    assert relative_error(result.vocals + result.accompaniment, audio) < 1e-12


def test_fixed_weight_solver_is_available_through_the_end_to_end_pipeline():
    audio = np.random.default_rng(83).standard_normal(256)
    spectrum = stft(audio, SMALL_STFT)
    weights = tuple(np.ones(min(spectrum.magnitude.shape)))
    result = separate(
        audio,
        config=PipelineConfig(
            stft=SMALL_STFT,
            max_iterations=2,
            solver="weighted_fixed",
            weighted_weights=weights,
        ),
    )

    assert result.rpca_result.weighting == "fixed"
    np.testing.assert_array_equal(result.rpca_result.weights, weights)
    assert result.diagnostics["lookahead_svd_decompositions"] == 0


def test_weighted_pipeline_parameters_are_in_normalized_magnitude_units():
    audio = np.random.default_rng(82).standard_normal(256)
    config = PipelineConfig(
        stft=SMALL_STFT,
        max_iterations=3,
        solver="weighted_reweighted",
        weight_constant=0.01,
        weight_epsilon=0.01,
    )
    reference = separate(audio, config=config)
    gain = 0.25
    scaled = separate(gain * audio, config=config)

    np.testing.assert_allclose(scaled.low_rank / gain, reference.low_rank, rtol=1e-12, atol=1e-13)
    np.testing.assert_allclose(scaled.sparse / gain, reference.sparse, rtol=1e-12, atol=1e-13)
    assert len(scaled.rpca_result.history) == len(reference.rpca_result.history)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"solver": "weighted_fixed"},
        {"solver": "weighted_reweighted", "weight_constant": 1.0},
        {"solver": "weighted_reweighted", "weight_epsilon": 1e-3},
        {
            "solver": "weighted_fixed",
            "weighted_weights": (1.0,),
            "svd_backend": "randomized",
            "target_rank": 1,
        },
    ],
)
def test_invalid_weighted_pipeline_settings_are_rejected(kwargs):
    with pytest.raises(ValueError):
        PipelineConfig(**kwargs)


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


def test_row_weights_clip_and_power_modes():
    levels = np.array([0.0, 0.001, 0.9, 1.1, 100.0])
    magnitude = levels[:, None] * np.ones((1, 5))
    assert frequency_row_weights(magnitude, "none") is None
    full = frequency_row_weights(magnitude, "clipped_full")
    partial = frequency_row_weights(magnitude, "partial")
    zero = frequency_row_weights(np.zeros((5, 5)), "clipped_full")
    assert full is not None and partial is not None and zero is not None
    np.testing.assert_allclose(full, [1.0, 4.0, 1.0 / 0.9, 1.0 / 1.1, 0.25])
    np.testing.assert_allclose(partial, np.sqrt([1.0, 4.0, 1.0 / 0.9, 1.0 / 1.1, 0.25]))
    assert np.all(zero == 1.0)


def test_row_scaling_is_opt_in_and_restores_weights():
    audio = np.random.default_rng(42).standard_normal(256)
    base = separate(audio, config=PipelineConfig(stft=SMALL_STFT, max_iterations=2))
    scaled = separate(
        audio,
        config=PipelineConfig(stft=SMALL_STFT, max_iterations=2, row_scaling="clipped_full"),
    )
    assert base.config.row_scaling == "none"
    assert base.row_weights is None
    assert base.diagnostics["row_weight_min"] == 1.0
    assert base.diagnostics["row_weight_max"] == 1.0
    assert scaled.row_weights is not None
    assert np.all((scaled.row_weights >= 0.25) & (scaled.row_weights <= 4.0))
    assert np.isfinite(scaled.vocals).all() and np.isfinite(scaled.accompaniment).all()
    np.testing.assert_allclose(
        scaled.low_rank,
        scaled.rpca_result.low_rank * scaled.scaling_factor / scaled.row_weights[:, None],
    )
    assert relative_error(scaled.vocals + scaled.accompaniment, audio) < 1e-12
    assert not np.allclose(base.vocals, scaled.vocals)


def test_invalid_row_scaling_is_rejected():
    with pytest.raises(ValueError):
        PipelineConfig(row_scaling="unknown")  # type: ignore[arg-type]


def test_rms_input_normalization_scales_row_weighted_magnitude():
    audio = np.random.default_rng(4).standard_normal(256)
    result = separate(
        audio,
        config=PipelineConfig(
            stft=SMALL_STFT,
            max_iterations=1,
            row_scaling="clipped_full",
            input_normalization="rms",
        ),
    )
    assert result.row_weights is not None
    scaled = result.spectrogram.magnitude * result.row_weights[:, None]
    expected = np.linalg.norm(scaled) / np.sqrt(scaled.size)
    assert result.scaling_factor == pytest.approx(expected)
    assert result.diagnostics["input_normalization"] == "rms"
    np.testing.assert_allclose(
        result.low_rank,
        result.rpca_result.low_rank * result.scaling_factor / result.row_weights[:, None],
    )
    with pytest.raises(ValueError):
        PipelineConfig(input_normalization="invalid")  # type: ignore[arg-type]


def test_cli_records_row_scaling_and_input_normalization(tmp_path, monkeypatch, capsys):
    path = tmp_path / "input.wav"
    sf.write(path, np.random.default_rng(41).standard_normal(256), 8000)
    output = tmp_path / "scaled-output"
    script = Path(__file__).resolve().parents[1] / "scripts" / "separate_audio.py"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(script),
            str(path),
            "--output-dir",
            str(output),
            "--n-fft",
            "64",
            "--hop-length",
            "16",
            "--max-iterations",
            "1",
            "--row-scaling",
            "clipped_full",
            "--input-normalization",
            "rms",
        ],
    )
    with pytest.raises(SystemExit) as error:
        runpy.run_path(str(script), run_name="__main__")
    assert error.value.code == 0
    run = json.loads((output / "run.json").read_text(encoding="utf-8"))
    assert run["config"]["row_scaling"] == "clipped_full"
    assert run["config"]["input_normalization"] == "rms"
    assert run["diagnostics"]["row_scaling"] == "clipped_full"
    assert run["diagnostics"]["input_normalization"] == "rms"
    assert run["diagnostics"]["row_weight_max"] > 1.0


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


@pytest.mark.parametrize("gain", [1.0, 2**-20])
@pytest.mark.parametrize("backend,rank", [("full", None), ("partial", 1), ("randomized", 1)])
def test_normalized_solver_agreement_and_coverage(gain, backend, rank):
    audio = np.random.default_rng(7).normal(size=256)
    options = {"mu": 100, "max_iterations": 1, "svd_backend": backend, "target_rank": rank}
    result = separate(gain * audio, config=PipelineConfig(stft=SMALL_STFT, **options))

    spectrum = stft(audio, SMALL_STFT)
    scale = np.linalg.norm(spectrum.magnitude)
    reference = ialm(spectrum.magnitude / scale, **options)
    np.testing.assert_allclose(result.low_rank / (gain * scale), reference.low_rank, atol=1e-13)
    np.testing.assert_allclose(result.sparse / (gain * scale), reference.sparse, atol=1e-13)
    np.testing.assert_array_equal(result.spectrogram.complex, gain * spectrum.complex)
    assert result.stop_reason == "max_iterations" and not result.converged
    steps = result.diagnostics["svt_history"]
    if rank:
        assert steps[0]["coverage"] == "insufficient"
        assert steps[0]["method"] == {"partial": "arpack", "randomized": "randomized"}[backend]
    else:
        assert steps == []


@pytest.mark.parametrize(
    "name,options,message",
    [
        ("vocals.wav", [], "aliases"),
        ("input.wav", ["--duration-seconds", "0.0001"], "at least"),
        ("input.wav", ["--svd-backend", "partial", "--target-rank", "100"], "target_rank"),
        ("input.wav", ["--start-seconds", "1e308"], "past the end"),
    ],
)
def test_cli_rejects_invalid_run(tmp_path, monkeypatch, capsys, name, options, message):
    path = tmp_path / name
    sf.write(path, np.ones(256), 8000)
    original = path.read_bytes()
    script = Path(__file__).resolve().parents[1] / "scripts" / "separate_audio.py"
    args = [
        str(script),
        str(path),
        "--output-dir",
        str(tmp_path),
        "--n-fft",
        "64",
        "--hop-length",
        "16",
        *options,
    ]
    monkeypatch.setattr(sys, "argv", args)
    with pytest.raises(SystemExit) as error:
        runpy.run_path(str(script), run_name="__main__")
    assert error.value.code == 2
    assert message in capsys.readouterr().err
    assert path.read_bytes() == original
    assert not (tmp_path / "run.json").exists()


@pytest.mark.parametrize(
    "mu,reason,coverage",
    [
        (1, "converged", "estimated_covered"),
        (3, "unverified_svt", "uncertain"),
        (100, "inexact_svt", "insufficient"),
    ],
)
def test_coverage_qualifies_outer_residual_stop(mu, reason, coverage):
    audio = np.random.default_rng(7).normal(size=256)
    config = PipelineConfig(
        stft=SMALL_STFT,
        svd_backend="partial",
        target_rank=1,
        mu=mu,
        max_iterations=1,
        tolerance=1e4,
        dual_tolerance=1e4,
    )
    diagnostics = separate(audio, config=config).diagnostics
    assert diagnostics["stop_reason"] == reason
    assert diagnostics["converged"] == (reason == "converged")
    assert diagnostics["svt_history"][0]["coverage"] == coverage


def test_cli_rejects_estimates_outside_float_wav_range(tmp_path, monkeypatch, capsys):
    path = tmp_path / "large.wav"
    sf.write(path, np.full(256, 1e40), 8000, subtype="DOUBLE")
    script = Path(__file__).resolve().parents[1] / "scripts" / "separate_audio.py"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(script),
            str(path),
            "--output-dir",
            str(tmp_path),
            "--n-fft",
            "64",
            "--hop-length",
            "16",
            "--max-iterations",
            "1",
        ],
    )
    with pytest.raises(SystemExit) as error:
        runpy.run_path(str(script), run_name="__main__")
    assert error.value.code == 2
    assert "FLOAT WAV range" in capsys.readouterr().err
    assert not (tmp_path / "vocals.wav").exists()


def test_cli_runs_weighted_reweighted_pipeline_and_records_parameters(
    tmp_path, monkeypatch, capsys
):
    path = tmp_path / "input.wav"
    sf.write(path, np.random.default_rng(84).standard_normal(256), 8000)
    output = tmp_path / "weighted-output"
    script = Path(__file__).resolve().parents[1] / "scripts" / "separate_audio.py"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(script),
            str(path),
            "--output-dir",
            str(output),
            "--n-fft",
            "64",
            "--hop-length",
            "16",
            "--max-iterations",
            "2",
            "--solver",
            "weighted_reweighted",
            "--weight-constant",
            "0.01",
            "--weight-epsilon",
            "0.01",
        ],
    )

    with pytest.raises(SystemExit) as error:
        runpy.run_path(str(script), run_name="__main__")

    assert error.value.code == 0
    assert "weighted_reweighted" in capsys.readouterr().out
    run = json.loads((output / "run.json").read_text(encoding="utf-8"))
    assert run["config"]["solver"] == "weighted_reweighted"
    assert run["config"]["weight_constant"] == 0.01
    assert run["diagnostics"]["svd_decompositions"] >= 1
    assert (output / "vocals.wav").is_file()
    assert (output / "accompaniment.wav").is_file()


def test_unit_weights_reproduce_classical_pipeline():
    audio = np.random.default_rng(85).standard_normal(256)

    spectrum = stft(audio, SMALL_STFT)
    weights = tuple(np.ones(min(spectrum.magnitude.shape)))

    common = {
        "stft": SMALL_STFT,
        "max_iterations": 100,
        "tolerance": 1e-7,
        "dual_tolerance": 1e-5,
    }

    classical = separate(
        audio,
        config=PipelineConfig(
            **common,
            solver="classical",
            svd_backend="full",
        ),
    )

    weighted = separate(
        audio,
        config=PipelineConfig(
            **common,
            solver="weighted_fixed",
            weighted_weights=weights,
        ),
    )

    for name in ("low_rank", "sparse", "vocals", "accompaniment"):
        np.testing.assert_allclose(
            getattr(weighted, name),
            getattr(classical, name),
            rtol=1e-10,
            atol=1e-12,
        )

    np.testing.assert_allclose(
        weighted.masks.vocal,
        classical.masks.vocal,
        rtol=1e-10,
        atol=1e-12,
    )

    np.testing.assert_allclose(
        weighted.masks.accompaniment,
        classical.masks.accompaniment,
        rtol=1e-10,
        atol=1e-12,
    )

    assert weighted.stop_reason == classical.stop_reason
    assert weighted.converged == classical.converged

    assert len(weighted.rpca_result.history) == len(classical.rpca_result.history)

    assert weighted.scaling_factor == classical.scaling_factor

    assert weighted.rpca_result.lookahead_svd_decompositions == 0
    assert weighted.rpca_result.svd_decompositions == (1 + len(weighted.rpca_result.history))
