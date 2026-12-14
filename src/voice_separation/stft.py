"""STFT/ISTFT front end with the matrix orientation used by the RPCA solvers.

The complex STFT has frequency along rows and time frames along columns,
shape ``(n_fft // 2 + 1, frames)``, so ``abs(stft(x))`` can be passed to
``voice_separation.rpca.ialm`` without transposition. Both transforms are
built from one ``scipy.signal.ShortTimeFFT`` object, so analysis and
synthesis always share window, hop, FFT length and padding.
"""

from dataclasses import dataclass
from numbers import Integral

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.signal import ShortTimeFFT, check_NOLA, get_window

from ._validation import real_array


def _positive_int(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, Integral):
        raise TypeError(f"{name} must be an integer")
    if value < 1:
        raise ValueError(f"{name} must be positive")
    return int(value)


@dataclass(frozen=True)
class STFTConfig:
    """Analysis parameters. Record the whole object in every run manifest.

    ``win_length`` defaults to ``n_fft``. The window is periodic (``fftbins``),
    as is usual for spectral analysis. Column ``j`` of the STFT is centred on
    sample ``(j + p_min) * hop_length``, where ``p_min = transform().p_min`` is
    the first slice index that still overlaps the signal. ``p_min`` is
    negative: for the default 2048/512 Hann transform it is -1, so the
    columns are centred on samples -512, 0, 512, ... and column 1, not column
    0, is centred on time zero. Use :attr:`Spectrogram.times` or
    :attr:`Spectrogram.frame_centers` rather than assuming ``j * hop_length``.
    The signal is implicitly zero-padded at both ends. The defaults match
    ``configs/experiment.example.toml``.
    """

    sample_rate: int = 44100
    n_fft: int = 2048
    hop_length: int = 512
    win_length: int | None = None
    window: str = "hann"

    def __post_init__(self) -> None:
        _positive_int("sample_rate", self.sample_rate)
        _positive_int("n_fft", self.n_fft)
        _positive_int("hop_length", self.hop_length)
        if self.win_length is not None:
            _positive_int("win_length", self.win_length)
        if self.effective_win_length > self.n_fft:
            raise ValueError("win_length must not exceed n_fft")
        if self.hop_length > self.effective_win_length:
            raise ValueError("hop_length must not exceed the window length")
        window = self.window_array()
        overlap = self.effective_win_length - self.hop_length
        # Nonzero overlap-add is the condition for the inverse STFT to exist.
        if not check_NOLA(window, self.effective_win_length, overlap):
            raise ValueError("window and hop violate the nonzero overlap-add condition")

    @property
    def effective_win_length(self) -> int:
        return self.n_fft if self.win_length is None else self.win_length

    @property
    def n_frequencies(self) -> int:
        return self.n_fft // 2 + 1

    def window_array(self) -> NDArray[np.float64]:
        return np.asarray(
            get_window(self.window, self.effective_win_length, fftbins=True), dtype=np.float64
        )

    def transform(self) -> ShortTimeFFT:
        return ShortTimeFFT(
            self.window_array(),
            hop=self.hop_length,
            fs=self.sample_rate,
            fft_mode="onesided",
            mfft=self.n_fft,
        )


@dataclass(frozen=True)
class Spectrogram:
    """Complex STFT plus everything needed to invert it to the original length."""

    complex: NDArray[np.complex128]
    length: int
    config: STFTConfig

    @property
    def magnitude(self) -> NDArray[np.float64]:
        return np.abs(self.complex)

    @property
    def phase(self) -> NDArray[np.float64]:
        return np.angle(self.complex)

    @property
    def frame_centers(self) -> NDArray[np.int64]:
        """Sample index on which each column's window is centred (may be negative)."""
        transform = self.config.transform()
        return (np.arange(self.complex.shape[1]) + transform.p_min) * self.config.hop_length

    @property
    def times(self) -> NDArray[np.float64]:
        """Centre time of each column in seconds (``ShortTimeFFT.t``)."""
        return np.asarray(self.config.transform().t(self.length), dtype=np.float64)


def to_mono(audio: ArrayLike, *, channel_axis: int = -1) -> NDArray[np.float64]:
    """Average channels. A one-dimensional input is returned as float64.

    Use one downmix policy for mixtures and references alike. ``soundfile``
    returns ``(samples, channels)``, hence the default ``channel_axis=-1``.
    """
    array = real_array(audio)
    if array.ndim == 1:
        return array
    if array.ndim != 2:
        raise ValueError("expected samples or a (samples, channels) array")
    return array.mean(axis=channel_axis)


def _signal(samples: ArrayLike) -> NDArray[np.float64]:
    array = real_array(samples)
    if array.ndim != 1 or array.size == 0:
        raise ValueError("expected a nonempty one-dimensional signal; downmix first")
    return array


def stft(samples: ArrayLike, config: STFTConfig | None = None) -> Spectrogram:
    """Complex one-sided STFT of a mono signal, shape ``(frequency, time)``."""
    config = STFTConfig() if config is None else config
    signal = _signal(samples)
    minimum = -(-config.effective_win_length // 2)
    if signal.size < minimum:
        raise ValueError(f"signal needs at least {minimum} samples for this window")
    spectrum = config.transform().stft(signal)
    return Spectrogram(np.asarray(spectrum, dtype=np.complex128), signal.size, config)


def istft(
    spectrum: ArrayLike,
    length: int,
    config: STFTConfig | None = None,
) -> NDArray[np.float64]:
    """Inverse of :func:`stft` with the same configuration, trimmed to ``length``.

    The input may be a masked copy of the mixture STFT. A modified spectrum is
    generally not the STFT of any signal; the result is then the least-squares
    overlap-add estimate.
    """
    config = STFTConfig() if config is None else config
    length = _positive_int("length", length)
    array = np.asarray(spectrum)
    if array.ndim != 2 or array.shape[0] != config.n_frequencies:
        raise ValueError(f"expected shape ({config.n_frequencies}, frames), got {array.shape}")
    if not np.isfinite(array).all():
        raise ValueError("spectrum must be finite")
    transform = config.transform()
    expected = transform.p_num(length)
    if array.shape[1] != expected:
        raise ValueError(f"{length} samples need {expected} frames, got {array.shape[1]}")
    signal = transform.istft(array.astype(np.complex128, copy=False), k1=length)
    return np.real(signal).astype(np.float64, copy=False)


def mixture(vocals: ArrayLike, accompaniment: ArrayLike) -> NDArray[np.float64]:
    """Mixture ``x = v + a`` under the project's additive model.

    Both sources must already share sample rate, channel policy and length.
    Use this, not the dataset's own mixture file, when the experiment requires
    the references to sum exactly to the input.
    """
    vocal = real_array(vocals)
    accomp = real_array(accompaniment)
    if vocal.shape != accomp.shape:
        raise ValueError(f"source shapes differ: {vocal.shape} vs {accomp.shape}")
    return vocal + accomp


def relative_error(estimate: ArrayLike, reference: ArrayLike) -> float:
    """``||estimate - reference||_2 / ||reference||_2``; zero reference gives the raw norm."""
    est = np.asarray(estimate, dtype=np.complex128)
    ref = np.asarray(reference, dtype=np.complex128)
    if est.shape != ref.shape:
        raise ValueError(f"shapes differ: {est.shape} vs {ref.shape}")
    scale = np.linalg.norm(ref.ravel())
    error = np.linalg.norm((est - ref).ravel())
    return float(error / scale) if scale > 0 else float(error)


__all__ = [
    "STFTConfig",
    "Spectrogram",
    "istft",
    "mixture",
    "relative_error",
    "stft",
    "to_mono",
]
