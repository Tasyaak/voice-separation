"""Separation metrics and aggregation for the evaluation harness.

Two families are kept apart and must never be mixed in one table:

* SI-SDR (scale-invariant SDR, Le Roux et al. 2019), implemented here in
  NumPy and usable without optional dependencies;
* BSS Eval SDR/SIR/SAR (Vincent et al. 2006) through ``mir_eval``
  (optional ``metrics`` extra, version pinned in ``uv.lock``), plus NSDR and
  the length-weighted GNSDR derived from it.

All functions take mono float signals of equal length, shaped ``(samples,)``.
Every value is in dB and larger is better.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from numbers import Integral
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray

from ._validation import real_array

SOURCES = ("vocals", "accompaniment")


def _pair(reference: ArrayLike, estimate: ArrayLike) -> tuple[NDArray, NDArray]:
    ref = real_array(reference)
    est = real_array(estimate)
    if ref.ndim != 1 or ref.size == 0:
        raise ValueError("expected a nonempty mono signal")
    if ref.shape != est.shape:
        raise ValueError(f"reference and estimate shapes differ: {ref.shape} vs {est.shape}")
    return ref, est


def _negligible(centered: NDArray, original: NDArray) -> bool:
    """True if ``centered`` is mean-removal round-off of ``original``.

    The bound is relative to the uncentred signal, so it is scale-invariant:
    a constant signal centred in floating point leaves residue of order
    ``log2(n) * eps * |mean|``, which must count as zero energy.
    """
    scale = float(np.linalg.norm(original))
    if scale == 0:
        return True
    # Pairwise summation keeps the error of the mean near log2(n) * eps.
    tolerance = 8.0 * (1.0 + np.log2(original.size)) * np.finfo(np.float64).eps
    return float(np.linalg.norm(centered)) <= tolerance * scale


def si_sdr(reference: ArrayLike, estimate: ArrayLike, *, zero_mean: bool = True) -> float:
    """Scale-invariant SDR in dB.

    ``alpha = <estimate, reference> / ||reference||^2``; the target is
    ``alpha * reference`` and everything else is distortion. Both signals are
    made zero-mean first unless ``zero_mean=False``.

    Policy for degenerate cases (no finite penalty is substituted):

    * ``nan`` -- undefined: the reference has zero energy (silent, or constant
      when centred), or the estimate has zero energy (silence is not recovery:
      target and distortion are both zero, a 0/0 ratio);
    * ``+inf`` -- a nonzero estimate that is an exact multiple of the reference;
    * ``-inf`` -- a nonzero estimate orthogonal to a valid reference.

    Zero energy after centring is decided relative to the uncentred signal, so
    the policy does not depend on the signal's scale.
    """
    ref, est = _pair(reference, estimate)
    raw_ref, raw_est = ref, est
    if zero_mean:
        ref = ref - ref.mean()
        est = est - est.mean()
    if _negligible(ref, raw_ref) or _negligible(est, raw_est):
        return float("nan")
    energy = float(ref @ ref)
    target = (float(est @ ref) / energy) * ref
    distortion = est - target
    target_energy = float(target @ target)
    distortion_energy = float(distortion @ distortion)
    if distortion_energy == 0:
        return float("inf")
    if target_energy == 0:
        return float("-inf")
    return float(10 * np.log10(target_energy / distortion_energy))


def score_difference(score: float, baseline: float) -> float:
    """``score - baseline`` with undefined cases made explicit.

    ``nan`` if either input is ``nan`` or both are the same infinity
    (``inf - inf``); otherwise ordinary IEEE arithmetic, so a finite baseline
    with an infinite score gives an infinite improvement.
    """
    if np.isnan(score) or np.isnan(baseline):
        return float("nan")
    if np.isinf(score) and np.isinf(baseline) and np.sign(score) == np.sign(baseline):
        return float("nan")
    return float(score - baseline)


@dataclass(frozen=True)
class BSSScores:
    """BSS Eval v3 scores for one track, in the order of ``SOURCES``."""

    sdr: NDArray[np.float64]
    sir: NDArray[np.float64]
    sar: NDArray[np.float64]


def bss_eval(references: ArrayLike, estimates: ArrayLike) -> BSSScores:
    """Whole-signal BSS Eval through ``mir_eval.separation.bss_eval_sources``.

    Inputs are ``(n_sources, samples)``. The permutation search is disabled:
    estimates must already be in reference order. Silent references are
    rejected by ``mir_eval``; split or skip such excerpts explicitly.
    """
    try:
        from mir_eval.separation import bss_eval_sources
    except ImportError as error:  # pragma: no cover - depends on installed extras
        raise ImportError("BSS Eval needs the optional 'metrics' extra (mir_eval)") from error
    ref = real_array(references, matrix=True)
    est = real_array(estimates, matrix=True)
    if ref.shape != est.shape:
        raise ValueError(f"shapes differ: {ref.shape} vs {est.shape}")
    sdr, sir, sar, _ = bss_eval_sources(ref, est, compute_permutation=False)
    return BSSScores(np.asarray(sdr), np.asarray(sir), np.asarray(sar))


def evaluate_track(
    references: Mapping[str, ArrayLike],
    estimates: Mapping[str, ArrayLike],
    mixture: ArrayLike,
    *,
    bss: bool = False,
) -> dict[str, dict[str, float]]:
    """Per-source scores for one track.

    Always reports ``si_sdr`` and ``si_sdr_improvement`` (estimate minus the
    unprocessed mixture used as the estimate; see :func:`score_difference`).
    Undefined scores are ``nan`` and are kept, never dropped (see
    :func:`si_sdr`), so a silent estimate of either source stays visible. With ``bss=True`` also reports
    ``sdr``, ``sir``, ``sar`` and ``nsdr = SDR(estimate) - SDR(mixture)``.
    Both sources are scored: vocal-only scores can hide accompaniment damage.
    """
    mix = real_array(mixture)
    result: dict[str, dict[str, float]] = {}
    for name in SOURCES:
        ref, est = _pair(references[name], estimates[name])
        _pair(ref, mix)
        value = si_sdr(ref, est)
        result[name] = {
            "si_sdr": value,
            "si_sdr_improvement": score_difference(value, si_sdr(ref, mix)),
        }
    if bss:
        ref = np.stack([np.asarray(references[name], dtype=np.float64) for name in SOURCES])
        est = np.stack([np.asarray(estimates[name], dtype=np.float64) for name in SOURCES])
        scores = bss_eval(ref, est)
        baseline = bss_eval(ref, np.stack([mix] * len(SOURCES)))
        for index, name in enumerate(SOURCES):
            result[name].update(
                sdr=float(scores.sdr[index]),
                sir=float(scores.sir[index]),
                sar=float(scores.sar[index]),
                nsdr=score_difference(float(scores.sdr[index]), float(baseline.sdr[index])),
            )
    return result


@dataclass(frozen=True)
class Summary:
    """Aggregate of per-track values. ``weighted_mean`` is GNSDR for NSDR inputs.

    ``count`` is the number of values aggregated; ``undefined`` the number of
    ``nan`` values excluded under ``undefined="omit"``; ``infinite`` the number
    of aggregated values that are infinite (the median stays meaningful; the
    mean may be infinite or ``nan``).
    """

    count: int
    undefined: int
    infinite: int
    mean: float
    median: float
    median_ci_low: float
    median_ci_high: float
    weighted_mean: float | None
    confidence: float
    resamples: int
    seed: int


def summarize(
    values: ArrayLike,
    *,
    weights: ArrayLike | None = None,
    undefined: Literal["raise", "omit"] = "raise",
    confidence: float = 0.95,
    resamples: int = 2000,
    seed: int = 0,
) -> Summary:
    """Mean, median and a percentile-bootstrap confidence interval of the median.

    ``weights`` (for example track lengths in samples) add a weighted mean;
    the length-weighted mean of NSDR is the GNSDR used in singing-voice
    separation papers. [verify] that the source paper weights by length.

    Infinite scores are aggregated as they are. Undefined (``nan``) scores
    raise by default; ``undefined="omit"`` excludes them and reports how many
    were excluded in ``Summary.undefined``, so nothing is dropped silently.
    """
    data = np.asarray(values, dtype=np.float64)
    if data.ndim != 1 or data.size == 0:
        raise ValueError("expected a nonempty one-dimensional array of per-track values")
    missing = np.isnan(data)
    if missing.any() and undefined == "raise":
        raise ValueError(f"{int(missing.sum())} undefined (nan) values; pass undefined='omit'")
    if undefined not in ("raise", "omit"):
        raise ValueError("undefined must be 'raise' or 'omit'")
    keep = ~missing
    if not keep.any():
        raise ValueError("no defined values to aggregate")
    if not 0 < confidence < 1:
        raise ValueError("confidence must lie in (0, 1)")
    if isinstance(resamples, bool) or not isinstance(resamples, Integral) or resamples < 1:
        raise ValueError("resamples must be a positive integer")
    weighted = None
    if weights is not None:
        weight = real_array(weights)
        if weight.shape != data.shape or (weight < 0).any():
            raise ValueError("weights must be nonnegative and match the values")
        weight = weight[keep]
        if weight.sum() == 0:
            raise ValueError("weights of the defined values sum to zero")
        with np.errstate(invalid="ignore"):
            weighted = float(np.sum(weight * data[keep]) / weight.sum())
    data = data[keep]
    rng = np.random.default_rng(seed)
    samples = rng.choice(data, size=(int(resamples), data.size), replace=True)
    tail = (1 - confidence) / 2
    with np.errstate(invalid="ignore"):  # interpolation between equal infinities
        medians = np.median(samples, axis=1)
        low, high = np.quantile(medians, [tail, 1 - tail])
    with np.errstate(invalid="ignore"):
        mean = float(data.mean())
        median = float(np.median(data))
    return Summary(
        count=int(data.size),
        undefined=int(missing.sum()),
        infinite=int(np.isinf(data).sum()),
        mean=mean,
        median=median,
        median_ci_low=float(low),
        median_ci_high=float(high),
        weighted_mean=weighted,
        confidence=float(confidence),
        resamples=int(resamples),
        seed=int(seed),
    )
