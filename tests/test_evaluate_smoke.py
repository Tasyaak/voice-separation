import csv
import json
import math
import runpy
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy.io import wavfile

from voice_separation.dataset import describe

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "evaluate_smoke.py"


def write_silent_validation(tmp_path):
    root = tmp_path / "data/extracted/DSD100subset"
    root.mkdir(parents=True)
    wav = root / "silence.wav"
    wavfile.write(wav, 44100, np.zeros((4096, 2), dtype=np.int16))
    entry, _ = describe(wav, root)
    track = {
        "id": "001",
        "name": "silent fixture",
        "split": "validation",
        "stems": dict.fromkeys(("vocals", "bass", "drums", "other"), entry),
        "accompaniment_stems": ["bass", "drums", "other"],
    }
    manifest = tmp_path / "data/manifests/dsd100subset.json"
    manifest.parent.mkdir()
    manifest.write_text(
        json.dumps(
            {"tracks": [track], "archive_sha256_expected": None, "archive_sha256_verified": None}
        ),
        encoding="utf-8",
    )
    return wav, manifest


@pytest.mark.parametrize("no_audio", [False, True])
def test_silent_validation_excerpt_completes(tmp_path, monkeypatch, no_audio):
    _, manifest = write_silent_validation(tmp_path)
    frozen = manifest.read_bytes()
    output = tmp_path / "results"
    monkeypatch.chdir(tmp_path)
    argv = [str(SCRIPT), "--output", str(output)]
    if no_audio:
        argv.append("--no-audio")
    monkeypatch.setattr(sys, "argv", argv)
    runpy.run_path(str(SCRIPT), run_name="__main__")
    assert manifest.read_bytes() == frozen

    record = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    rpca = record["tracks"][0]["rpca"]
    assert rpca["stop_reason"] == "zero_input" and rpca["iterations"] == 0
    assert rpca["final_rank"] == 0 and rpca["sparse_fraction"] == 0
    assert rpca["primal_residual"] is None and rpca["dual_residual"] is None
    with (output / "metrics.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == len(record["summary"]) == 8
    assert all(math.isnan(float(row["si_sdr_db"])) for row in rows)
    assert all(math.isnan(float(row["si_sdr_improvement_db"])) for row in rows)
    for stats in record["summary"].values():
        assert stats == {"median_si_sdr_db": None, "n": 0, "undefined": 1}
    if no_audio:
        assert not (output / "audio").exists()
    else:
        files = list((output / "audio" / "001").glob("*.wav"))
        assert len(files) == 7
        for path in files:
            rate, signal = wavfile.read(path)
            assert rate == 44100
            np.testing.assert_array_equal(signal, np.zeros(4096, dtype=np.int16))


def test_altered_validation_wav_is_rejected(tmp_path, monkeypatch):
    wav, manifest = write_silent_validation(tmp_path)
    frozen = manifest.read_bytes()
    rate, signal = wavfile.read(wav)
    signal[0, 0] = 1
    wavfile.write(wav, rate, signal)
    output = tmp_path / "results"
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "--output", str(output), "--no-audio"])
    with pytest.raises(ValueError, match="sha256"):
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert manifest.read_bytes() == frozen
    assert not output.exists()
