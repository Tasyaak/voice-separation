"""Time-frequency masks built from RPCA components, and source reconstruction.

Masks are a post-processing heuristic, not part of the PCP objective. Every
mask here is complementary, ``W_a = 1 - W_v``, and is applied to the original
complex mixture STFT. Hence both estimates reuse the mixture phase and the two
masked spectra add up to the mixture spectrum exactly (up to rounding).
"""

from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray

from ._validation import finite_scalar, real_array
from .stft import Spectrogram, STFTConfig, istft

MaskKind = Literal["soft", "binary"]


@dataclass(frozen=True)
class Masks:
    """Complementary vocal and accompaniment masks with the settings used."""

    vocal: NDArray[np.float64]
    accompaniment: NDArray[np.float64]
    kind: MaskKind
    power: float
    epsilon: float
    clipped_entries: int

    def apply(self, mixture: ArrayLike) -> tuple[NDArray[np.complex128], NDArray[np.complex128]]:
        """Masked complex spectra ``(W_v * X, W_a * X)`` of the mixture ``X``."""
        spectrum = np.asarray(mixture)
        if spectrum.shape != self.vocal.shape:
            raise ValueError(f"mask shape {self.vocal.shape} != spectrum shape {spectrum.shape}")
        spectrum = spectrum.astype(np.complex128, copy=False)
        return self.vocal * spectrum, self.accompaniment * spectrum


def _components(low_rank: ArrayLike, sparse: ArrayLike):
    background = real_array(low_rank, matrix=True)
    foreground = real_array(sparse, matrix=True)
    if background.shape != foreground.shape:
        raise ValueError(f"component shapes differ: {background.shape} vs {foreground.shape}")
    return background, foreground


def masks_from_components(
    low_rank: ArrayLike,
    sparse: ArrayLike,
    *,
    kind: MaskKind = "soft",
    power: float = 1.0,
    epsilon: float = 1e-12,
) -> Masks:
    """Masks from the low-rank (accompaniment) and sparse (vocal) parts.

    RPCA components can be signed, so magnitudes ``|S|`` and ``|L|`` are used;
    ``clipped_entries`` counts entries where either component was negative.

    * ``soft``: ``W_v = |S|^p / (|S|^p + |L|^p + epsilon)``.
    * ``binary``: ``W_v = 1`` where ``|S| > |L|``, else 0 (ties go to the
      accompaniment).

    ``epsilon`` is added to the soft-mask denominator. Empty bins (both parts
    zero) therefore go to the accompaniment, but ``epsilon`` also shifts quiet
    nonzero bins toward the accompaniment wherever ``|S|^p + |L|^p`` is not
    much larger than it: for ``|S| = |L| = 1e-6``, ``p = 2`` and the default
    ``epsilon = 1e-12`` the vocal weight is 1/3, not 1/2. The effect depends
    on the input scale, so record ``power``, ``epsilon`` and any input scaling
    with every result. [verify] the paper's choice of ``p``.

    The ratio is evaluated after dividing both parts by ``max(|S|, |L|)`` per
    bin, so ``|S|^p`` and ``|L|^p`` cannot overflow; the result equals the
    unscaled formula up to rounding for any finite input.
    """
    background, foreground = _components(low_rank, sparse)
    power = finite_scalar("power", power)
    epsilon = finite_scalar("epsilon", epsilon)
    clipped = int(np.count_nonzero((background < 0) | (foreground < 0)))
    background = np.abs(background)
    foreground = np.abs(foreground)
    if kind == "soft":
        largest = np.maximum(foreground, background)
        active = largest > 0
        vocal = np.zeros_like(largest)
        with np.errstate(over="ignore", under="ignore", divide="ignore"):
            share = np.divide(foreground, largest, out=np.zeros_like(largest), where=active)
            other = np.divide(background, largest, out=np.zeros_like(largest), where=active)
            numerator = share**power
            # epsilon / max^p: +inf when max^p underflows, which sends the bin
            # to the accompaniment, the epsilon-dominated limit.
            guard = epsilon / largest[active] ** power
            vocal[active] = numerator[active] / (numerator[active] + other[active] ** power + guard)
        if not np.isfinite(vocal).all():
            raise FloatingPointError("non-finite soft mask")
    elif kind == "binary":
        vocal = (foreground > background).astype(np.float64)
    else:
        raise ValueError(f"unknown mask kind {kind!r}")
    vocal = np.clip(vocal, 0.0, 1.0)
    return Masks(vocal, 1.0 - vocal, kind, power, epsilon, clipped)


def ideal_ratio_masks(
    vocal_magnitude: ArrayLike,
    accompaniment_magnitude: ArrayLike,
    *,
    power: float = 2.0,
    epsilon: float = 1e-12,
) -> Masks:
    """Oracle ratio masks from the true source magnitudes (upper reference).

    Needs the reference stems, so it is an evaluation baseline only, never a
    method. ``power=2`` is the usual ideal ratio mask on power spectra.
    """
    return masks_from_components(
        accompaniment_magnitude, vocal_magnitude, kind="soft", power=power, epsilon=epsilon
    )


@dataclass(frozen=True)
class Separation:
    """Time-domain estimates with the masks and STFT settings that produced them."""

    vocals: NDArray[np.float64]
    accompaniment: NDArray[np.float64]
    masks: Masks
    config: STFTConfig


def reconstruct(mixture: Spectrogram, masks: Masks) -> Separation:
    """Apply complementary masks to the mixture STFT and invert both parts.

    The outputs have the original signal length. Because the masks sum to one
    and share the mixture phase, ``vocals + accompaniment`` equals the
    ISTFT of the mixture spectrum, which is the mixture up to round-trip error.
    """
    vocal_spectrum, accompaniment_spectrum = masks.apply(mixture.complex)
    vocals = istft(vocal_spectrum, mixture.length, mixture.config)
    accompaniment = istft(accompaniment_spectrum, mixture.length, mixture.config)
    return Separation(vocals, accompaniment, masks, mixture.config)


def mask_diagnostics(masks: Masks) -> dict[str, float]:
    """Range and complementarity checks to store next to every separation."""
    total = masks.vocal + masks.accompaniment
    return {
        "vocal_min": float(masks.vocal.min()),
        "vocal_max": float(masks.vocal.max()),
        "vocal_mean": float(masks.vocal.mean()),
        "complement_error": float(np.abs(total - 1.0).max()),
        "clipped_entries": float(masks.clipped_entries),
    }
