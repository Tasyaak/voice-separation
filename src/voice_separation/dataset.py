"""Dataset file identity: describe WAV files for a manifest and verify them later.

The split manifest (DATA-01) freezes, for every file, its SHA-256 digest and
the header fields that matter for alignment. Evaluation must call
:func:`load_verified` so that a truncated, re-encoded or resampled file is
rejected before any cropping or transformation.
"""

import hashlib
import warnings
from pathlib import Path

from numpy.typing import NDArray
from scipy.io import wavfile

FIELDS = ("sha256", "sample_rate", "channels", "frames", "dtype")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def read_wav(path: Path) -> tuple[int, NDArray]:
    """Samples as stored (integer PCM stays integer), shape ``(frames, channels)``."""
    with warnings.catch_warnings():
        # DSD100 files carry a LIST chunk that SciPy reports and skips.
        warnings.simplefilter("ignore", wavfile.WavFileWarning)
        rate, data = wavfile.read(path)
    return int(rate), data


def describe(path: Path, root: Path) -> tuple[dict, NDArray]:
    """Manifest entry for one file, and its samples."""
    rate, data = read_wav(path)
    entry = {
        "path": Path(path).relative_to(root).as_posix(),
        "sha256": sha256(path),
        "sample_rate": rate,
        "channels": 1 if data.ndim == 1 else int(data.shape[1]),
        "frames": int(data.shape[0]),
        "dtype": str(data.dtype),
        "duration_s": round(data.shape[0] / rate, 6),
    }
    return entry, data


def load_verified(root: Path, entry: dict) -> tuple[int, NDArray]:
    """Read a manifest file and check it against the frozen entry.

    Raises ``ValueError`` on any mismatch of digest, sample rate, channels,
    frame count or sample type. Returns the sample rate and stored samples.
    """
    path = Path(root) / entry["path"]
    actual, data = describe(path, Path(root))
    mismatched = [
        f"{field}: manifest {entry[field]!r}, file {actual[field]!r}"
        for field in FIELDS
        if entry[field] != actual[field]
    ]
    if mismatched:
        raise ValueError(f"{entry['path']} does not match the manifest; " + "; ".join(mismatched))
    return actual["sample_rate"], data


def check_consistent(reference: dict, other: dict) -> None:
    """Stems of one track must share rate, channels, frames and sample type."""
    for field in ("sample_rate", "channels", "frames", "dtype"):
        if reference[field] != other[field]:
            raise ValueError(
                f"{other['path']}: {field} {other[field]!r} differs from "
                f"{reference['path']} ({reference[field]!r})"
            )


__all__ = ["FIELDS", "check_consistent", "describe", "load_verified", "read_wav", "sha256"]
