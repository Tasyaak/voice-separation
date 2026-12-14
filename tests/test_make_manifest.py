import importlib.util
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "make_manifest.py"


def load_script():
    spec = importlib.util.spec_from_file_location("make_manifest", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_track(root: Path, split: str, name: str, offset: int) -> None:
    rng = np.random.default_rng(offset)
    stems = {
        s: rng.integers(-1000, 1000, size=(400, 2), dtype=np.int16)
        for s in ("vocals", "bass", "drums", "other")
    }
    mix = sum(stem.astype(np.int64) for stem in stems.values())
    mix[0, 0] += offset  # a known mixture/stem disagreement
    for stem, data in stems.items():
        path = root / "Sources" / split / name / f"{stem}.wav"
        path.parent.mkdir(parents=True, exist_ok=True)
        wavfile.write(path, 44100, data)
    path = root / "Mixtures" / split / name / "mixture.wav"
    path.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(path, 44100, mix.astype(np.int16))


def test_manifest_records_splits_checksums_and_residual(tmp_path):
    write_track(tmp_path, "Dev", "001 - A - B", 0)
    write_track(tmp_path, "Test", "002 - C - D", 7)
    manifest = load_script().build(tmp_path)
    json.dumps(manifest)
    by_id = {track["id"]: track for track in manifest["tracks"]}
    assert by_id["001"]["split"] == "validation" and by_id["002"]["split"] == "test"
    assert by_id["001"]["mixture_minus_stems_max_abs"] == 0
    assert by_id["002"]["mixture_minus_stems_max_abs"] == 7
    stem = by_id["001"]["stems"]["vocals"]
    assert stem["sample_rate"] == 44100 and stem["channels"] == 2 and stem["frames"] == 400
    assert len(stem["sha256"]) == 64 and stem["path"].startswith("Sources/Dev/")
