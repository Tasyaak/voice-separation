from dataclasses import asdict, dataclass, field
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.linalg import norm

from .masks import Masks, Separation, mask_diagnostics, masks_from_components, reconstruct
from .rpca import RPCAResult, SVDBackend, ialm
from .stft import Spectrogram, STFTConfig, stft, to_mono
from .weighted_rpca import WeightedRPCAResult, weighted_ialm

MaskKind = Literal["soft", "binary"]
SolverKind = Literal["classical", "weighted_fixed", "weighted_reweighted"]
RowScaling = Literal["none", "partial", "clipped_full"]
InputNormalization = Literal["frobenius", "rms"]


def frequency_row_weights(
    magnitude: NDArray[np.float64], mode: RowScaling
) -> NDArray[np.float64] | None:
    """Compute experimental frequency-row weights for magnitude spectrograms.

    ``partial`` uses the square root of a clipped RMS-equalizing ratio;
    ``clipped_full`` uses the ratio itself. Quiet rows are boosted at most 4x
    and loud rows attenuated at most 4x. Exact zero rows have unit weight.
    """
    if mode == "none":
        return None
    if mode not in ("partial", "clipped_full"):
        raise ValueError(f"unknown row scaling {mode!r}")
    peak = float(magnitude.max())
    if peak == 0.0:
        return np.ones(magnitude.shape[0], dtype=np.float64)
    rms = np.sqrt(np.mean(np.square(magnitude / peak), axis=1))
    live = rms > 0.0
    reference = float(np.median(rms[live]))
    ratio = np.ones_like(rms)
    ratio[live] = reference / np.maximum(rms[live], reference / 4.0)
    clipped = np.clip(ratio, 0.25, 4.0)
    return clipped if mode == "clipped_full" else np.sqrt(clipped)


@dataclass(frozen=True)
class PipelineConfig:
    """Settings for the waveform-to-waveform RPCA pipeline.

    ``mu`` is expressed in normalized-magnitude units because the pipeline
    scales the STFT magnitude to unit Frobenius norm before calling IALM.
    ``weight_constant`` and ``weight_epsilon`` are also in normalized-
    magnitude units. Convert original-magnitude parameters by dividing them
    by the pipeline's Frobenius scaling factor. Partial and randomized SVD
    backends are supported for the classical solver only.
    """

    stft: STFTConfig = field(default_factory=STFTConfig)
    lambda_scale: float = 1.0
    tolerance: float = 1e-7
    dual_tolerance: float = 1e-5
    max_iterations: int = 5000
    mu: float | None = None
    rho: float = 1.6
    svd_backend: SVDBackend = "full"
    target_rank: int | None = None
    mask_kind: MaskKind = "soft"
    mask_power: float = 1.0
    mask_epsilon: float = 1e-12
    row_scaling: RowScaling = "none"
    input_normalization: InputNormalization = "frobenius"
    oversampling: int = 8
    power_iterations: int = 1
    random_state: int = 0
    solver: SolverKind = "classical"
    weighted_weights: tuple[float, ...] | None = None
    weight_constant: float | None = None
    weight_epsilon: float | None = None

    def __post_init__(self) -> None:
        if self.svd_backend == "full" and self.target_rank is not None:
            raise ValueError("target_rank requires a fixed-rank backend")
        if self.svd_backend in ("partial", "randomized") and self.target_rank is None:
            raise ValueError(f"target_rank is required with svd_backend='{self.svd_backend}'")
        if self.svd_backend not in ("full", "partial", "randomized"):
            raise ValueError("svd_backend must be 'full', 'partial' or 'randomized'")
        if self.solver not in ("classical", "weighted_fixed", "weighted_reweighted"):
            raise ValueError("unknown RPCA solver")
        weighted_parameters = (
            self.weighted_weights is not None
            or self.weight_constant is not None
            or self.weight_epsilon is not None
        )
        if self.solver == "classical" and weighted_parameters:
            raise ValueError("weighted parameters require a weighted solver")
        if self.solver != "classical" and self.svd_backend != "full":
            raise ValueError("weighted RPCA currently requires the full-SVD backend")
        if self.solver == "weighted_fixed":
            if self.weighted_weights is None:
                raise ValueError("weighted_weights are required for weighted_fixed")
            if self.weight_constant is not None or self.weight_epsilon is not None:
                raise ValueError("inverse-weight parameters do not apply to weighted_fixed")
        if self.solver == "weighted_reweighted":
            if self.weighted_weights is not None:
                raise ValueError("weighted_weights do not apply to weighted_reweighted")
            if self.weight_constant is None or self.weight_epsilon is None:
                raise ValueError(
                    "weight_constant and weight_epsilon are required for weighted_reweighted"
                )
        if self.mask_kind not in ("soft", "binary"):
            raise ValueError("mask_kind must be 'soft' or 'binary'")
        if self.row_scaling not in ("none", "partial", "clipped_full"):
            raise ValueError("row_scaling must be 'none', 'partial', or 'clipped_full'")
        if self.input_normalization not in ("frobenius", "rms"):
            raise ValueError("input_normalization must be 'frobenius' or 'rms'")


@dataclass(frozen=True)
class PipelineResult:
    """Separation outputs and diagnostics needed to reproduce the run.

    ``rpca_result`` contains the solver iterates in normalized units.
    ``low_rank`` and ``sparse`` are restored to the original STFT-magnitude
    units and are the components used to construct the masks.
    """

    separation: Separation
    rpca_result: RPCAResult | WeightedRPCAResult
    low_rank: NDArray[np.float64]
    sparse: NDArray[np.float64]
    scaling_factor: float
    config: PipelineConfig
    mixture_spectrogram: Spectrogram
    row_weights: NDArray[np.float64] | None = None

    @property
    def vocals(self) -> NDArray[np.float64]:
        return self.separation.vocals

    @property
    def accompaniment(self) -> NDArray[np.float64]:
        return self.separation.accompaniment

    @property
    def masks(self) -> Masks:
        return self.separation.masks

    @property
    def spectrogram(self) -> Spectrogram:
        """Original complex mixture STFT used for mask application."""
        return self.mixture_spectrogram

    @property
    def converged(self) -> bool:
        return self.rpca_result.converged

    @property
    def stop_reason(self) -> str:
        return self.rpca_result.stop_reason

    @property
    def diagnostics(self) -> dict[str, object]:
        final = self.rpca_result.history[-1] if self.rpca_result.history else None
        diagnostics: dict[str, object] = {
            "scaling_factor": self.scaling_factor,
            "solver": self.config.solver,
            "stop_reason": self.stop_reason,
            "converged": self.converged,
            "iterations": len(self.rpca_result.history),
            "primal_residual": final.primal_residual if final else 0.0,
            "dual_residual": final.dual_residual if final else 0.0,
            "lambda": self.rpca_result.lambda_,
            "effective_rank": final.rank if final else 0,
            "mask": mask_diagnostics(self.masks),
            "row_scaling": self.config.row_scaling,
            "input_normalization": self.config.input_normalization,
            "row_weight_min": float(self.row_weights.min())
            if self.row_weights is not None
            else 1.0,
            "row_weight_max": float(self.row_weights.max())
            if self.row_weights is not None
            else 1.0,
        }
        if isinstance(self.rpca_result, WeightedRPCAResult):
            diagnostics.update(
                {
                    "weighted_history": [asdict(step) for step in self.rpca_result.history],
                    "weighting": self.rpca_result.weighting,
                    "final_weights": self.rpca_result.weights.tolist(),
                    "weight_constant": self.rpca_result.weight_constant,
                    "weight_epsilon": self.rpca_result.weight_epsilon,
                    "svd_decompositions": self.rpca_result.svd_decompositions,
                    "lookahead_svd_decompositions": self.rpca_result.lookahead_svd_decompositions,
                }
            )
        else:
            diagnostics["svt_history"] = [asdict(step) for step in self.rpca_result.svt_history]
        return diagnostics


def separate(
    audio: ArrayLike,
    *,
    config: PipelineConfig | None = None,
    channel_axis: int = -1,
) -> PipelineResult:
    """Separate a mono or multichannel waveform into vocal and accompaniment.

    Multichannel input is averaged using ``channel_axis``. The pipeline then
    computes a complex STFT, applies one scalar normalization to its magnitude,
    runs the selected RPCA solver, restores component units, builds complementary masks,
    and applies them to the original complex STFT. The input is assumed to
    already use ``config.stft.sample_rate``; resampling and audio-file I/O are
    intentionally outside this numerical function.

    Opt-in ``row_scaling`` multiplies frequency rows by positive weights before
    the solver and undoes them on both returned components. It changes the
    objective: plain PCP on ``D @ magnitude`` minimizes
    ``||D @ L||_* + lambda sum(w_i |S_ij|)`` in original units. Default
    ``none`` preserves the classical baseline. ``input_normalization`` selects
    Frobenius (default) or RMS scalar normalization; it affects the solver's
    stopping scale.
    """
    settings = PipelineConfig() if config is None else config
    waveform = to_mono(audio, channel_axis=channel_axis)
    mixture_spectrogram = stft(waveform, settings.stft)
    magnitude = mixture_spectrogram.magnitude
    weights = frequency_row_weights(magnitude, settings.row_scaling)
    scaled_magnitude = magnitude if weights is None else magnitude * weights[:, None]
    scale = float(norm(scaled_magnitude.ravel()))
    if settings.input_normalization == "rms" and scale > 0.0:
        scale /= float(np.sqrt(scaled_magnitude.size))
    if not np.isfinite(scale):
        raise FloatingPointError("STFT magnitude Frobenius norm is not finite")

    if scale == 0.0:
        normalized_magnitude = np.zeros_like(magnitude)
    else:
        normalized_magnitude = scaled_magnitude / scale

    common_options = {
        "lambda_scale": settings.lambda_scale,
        "tolerance": settings.tolerance,
        "dual_tolerance": settings.dual_tolerance,
        "max_iterations": settings.max_iterations,
        "mu": settings.mu,
        "rho": settings.rho,
    }
    if settings.solver == "classical":
        rpca_result = ialm(
            normalized_magnitude,
            **common_options,
            svd_backend=settings.svd_backend,
            target_rank=settings.target_rank,
            oversampling=settings.oversampling,
            power_iterations=settings.power_iterations,
            random_state=settings.random_state,
        )
    elif settings.solver == "weighted_fixed":
        assert settings.weighted_weights is not None
        rpca_result = weighted_ialm(
            normalized_magnitude,
            weights=settings.weighted_weights,
            **common_options,
        )
    else:
        assert settings.weight_constant is not None and settings.weight_epsilon is not None
        rpca_result = weighted_ialm(
            normalized_magnitude,
            weight_constant=settings.weight_constant,
            weight_epsilon=settings.weight_epsilon,
            **common_options,
        )
    restore = scale if weights is None else scale / weights[:, None]
    low_rank = rpca_result.low_rank * restore
    sparse = rpca_result.sparse * restore
    masks = masks_from_components(
        low_rank,
        sparse,
        kind=settings.mask_kind,
        power=settings.mask_power,
        epsilon=settings.mask_epsilon,
    )
    separated = reconstruct(mixture_spectrogram, masks)
    return PipelineResult(
        separation=separated,
        rpca_result=rpca_result,
        low_rank=low_rank,
        sparse=sparse,
        scaling_factor=scale,
        config=settings,
        mixture_spectrogram=mixture_spectrogram,
        row_weights=weights,
    )


__all__ = ["PipelineConfig", "PipelineResult", "frequency_row_weights", "separate"]
