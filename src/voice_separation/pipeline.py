from dataclasses import asdict, dataclass, field
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.linalg import norm

from .masks import Masks, Separation, mask_diagnostics, masks_from_components, reconstruct
from .rpca import RPCAResult, SVDBackend, ialm
from .stft import Spectrogram, STFTConfig, stft, to_mono

MaskKind = Literal["soft", "binary"]


@dataclass(frozen=True)
class PipelineConfig:
    """Settings for the baseline waveform-to-waveform RPCA pipeline.

    ``mu`` is expressed in normalized-magnitude units because the pipeline
    scales the STFT magnitude to unit Frobenius norm before calling IALM.
    Both partial and randomized backends accept a fixed rank cap.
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
    oversampling: int = 8
    power_iterations: int = 1
    random_state: int = 0

    def __post_init__(self) -> None:
        if self.svd_backend == "full" and self.target_rank is not None:
            raise ValueError("target_rank requires a fixed-rank backend")
        if self.svd_backend in ("partial", "randomized") and self.target_rank is None:
            raise ValueError(f"target_rank is required with svd_backend='{self.svd_backend}'")
        if self.svd_backend not in ("full", "partial", "randomized"):
            raise ValueError("svd_backend must be 'full', 'partial' or 'randomized'")
        if self.mask_kind not in ("soft", "binary"):
            raise ValueError("mask_kind must be 'soft' or 'binary'")


@dataclass(frozen=True)
class PipelineResult:
    """Separation outputs and diagnostics needed to reproduce the run.

    ``rpca_result`` contains the solver iterates in normalized units.
    ``low_rank`` and ``sparse`` are restored to the original STFT-magnitude
    units and are the components used to construct the masks.
    """

    separation: Separation
    rpca_result: RPCAResult
    low_rank: NDArray[np.float64]
    sparse: NDArray[np.float64]
    scaling_factor: float
    config: PipelineConfig
    mixture_spectrogram: Spectrogram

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
        return {
            "scaling_factor": self.scaling_factor,
            "stop_reason": self.stop_reason,
            "converged": self.converged,
            "iterations": len(self.rpca_result.history),
            "primal_residual": final.primal_residual if final else 0.0,
            "dual_residual": final.dual_residual if final else 0.0,
            "lambda": self.rpca_result.lambda_,
            "effective_rank": final.rank if final else 0,
            "svt_history": [asdict(step) for step in self.rpca_result.svt_history],
            "mask": mask_diagnostics(self.masks),
        }


def separate(
    audio: ArrayLike,
    *,
    config: PipelineConfig | None = None,
    channel_axis: int = -1,
) -> PipelineResult:
    """Separate a mono or multichannel waveform into vocal and accompaniment.

    Multichannel input is averaged using ``channel_axis``. The pipeline then
    computes a complex STFT, applies one Frobenius-norm scale to its magnitude,
    runs classical IALM, restores component units, builds complementary masks,
    and applies them to the original complex STFT. The input is assumed to
    already use ``config.stft.sample_rate``; resampling and audio-file I/O are
    intentionally outside this numerical function.
    """
    settings = PipelineConfig() if config is None else config
    waveform = to_mono(audio, channel_axis=channel_axis)
    mixture_spectrogram = stft(waveform, settings.stft)
    magnitude = mixture_spectrogram.magnitude
    scale = float(norm(magnitude.ravel()))
    if not np.isfinite(scale):
        raise FloatingPointError("STFT magnitude Frobenius norm is not finite")

    if scale == 0.0:
        normalized_magnitude = np.zeros_like(magnitude)
    else:
        normalized_magnitude = magnitude / scale

    rpca_result = ialm(
        normalized_magnitude,
        lambda_scale=settings.lambda_scale,
        tolerance=settings.tolerance,
        dual_tolerance=settings.dual_tolerance,
        max_iterations=settings.max_iterations,
        mu=settings.mu,
        rho=settings.rho,
        svd_backend=settings.svd_backend,
        target_rank=settings.target_rank,
        oversampling=settings.oversampling,
        power_iterations=settings.power_iterations,
        random_state=settings.random_state,
    )
    low_rank = rpca_result.low_rank * scale
    sparse = rpca_result.sparse * scale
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
    )


__all__ = ["PipelineConfig", "PipelineResult", "separate"]
