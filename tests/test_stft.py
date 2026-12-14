import numpy as np
import pytest

from voice_separation.stft import STFTConfig, istft, mixture, relative_error, stft, to_mono

CONFIGS = [
    STFTConfig(),
    STFTConfig(n_fft=1024, hop_length=256),
    STFTConfig(n_fft=2048, hop_length=512, win_length=1024),
    STFTConfig(sample_rate=16000, n_fft=512, hop_length=128, window="hamming"),
]


@pytest.fixture
def signal():
    return np.random.default_rng(0).standard_normal(20_011)


@pytest.mark.parametrize("config", CONFIGS)
def test_roundtrip_recovers_signal_and_length(signal, config):
    spectrogram = stft(signal, config)
    assert spectrogram.complex.shape[0] == config.n_frequencies
    restored = istft(spectrogram.complex, spectrogram.length, config)
    assert restored.shape == signal.shape
    assert relative_error(restored, signal) < 1e-12


@pytest.mark.parametrize("length", [1024, 1025, 4097, 44100])
def test_roundtrip_for_lengths_not_multiple_of_hop(length):
    x = np.random.default_rng(length).standard_normal(length)
    spectrogram = stft(x)
    np.testing.assert_allclose(istft(spectrogram.complex, length), x, atol=1e-12)


def test_orientation_is_frequency_by_time():
    config = STFTConfig(n_fft=256, hop_length=64)
    spectrogram = stft(np.zeros(1000), config)
    assert spectrogram.complex.shape == (129, config.transform().p_num(1000))
    assert spectrogram.magnitude.shape == spectrogram.phase.shape == spectrogram.complex.shape


def test_mixture_is_additive_in_time_and_stft():
    rng = np.random.default_rng(1)
    vocals, accompaniment = rng.standard_normal((2, 8000))
    x = mixture(vocals, accompaniment)
    np.testing.assert_array_equal(x, vocals + accompaniment)
    config = STFTConfig(n_fft=512, hop_length=128)
    total = stft(vocals, config).complex + stft(accompaniment, config).complex
    assert relative_error(total, stft(x, config).complex) < 1e-13


def test_magnitude_is_not_additive():
    # |V + A| != |V| + |A| in general: the RPCA model is an approximation.
    t = np.arange(4096) / 4096
    v = np.sin(2 * np.pi * 64 * t)
    a = -v
    config = STFTConfig(n_fft=256, hop_length=64)
    mix_mag = stft(mixture(v, a), config).magnitude
    sum_mag = stft(v, config).magnitude + stft(a, config).magnitude
    assert mix_mag.max() < 1e-9 < sum_mag.max()


def test_sinusoid_peaks_at_expected_bin():
    config = STFTConfig(sample_rate=8000, n_fft=512, hop_length=128)
    frequency = 1000.0
    x = np.sin(2 * np.pi * frequency * np.arange(8000) / config.sample_rate)
    magnitude = stft(x, config).magnitude
    peak = np.argmax(magnitude[:, magnitude.shape[1] // 2])
    assert peak == round(frequency * config.n_fft / config.sample_rate)


def test_to_mono_averages_channels():
    stereo = np.array([[1.0, 3.0], [2.0, 4.0], [0.0, 0.0]])
    np.testing.assert_array_equal(to_mono(stereo), [2.0, 3.0, 0.0])
    np.testing.assert_array_equal(to_mono([1, 2]), [1.0, 2.0])


@pytest.mark.parametrize(
    "kwargs",
    [
        {"n_fft": 0},
        {"hop_length": 4096},
        {"win_length": 4096},
        {"n_fft": 2048, "hop_length": 2048, "window": "hann"},
    ],
)
def test_invalid_configs_are_rejected(kwargs):
    with pytest.raises((ValueError, TypeError)):
        STFTConfig(**kwargs)


def test_bad_inputs_are_rejected():
    with pytest.raises(ValueError):
        stft(np.zeros((10, 2)))
    with pytest.raises(ValueError):
        stft(np.array([np.nan] * 4096))
    with pytest.raises(ValueError):
        stft(np.zeros(10))
    with pytest.raises(ValueError):
        mixture(np.zeros(4), np.zeros(5))
    spectrogram = stft(np.zeros(4096))
    with pytest.raises(ValueError):
        istft(spectrogram.complex[:, :-1], 4096)
    with pytest.raises(ValueError):
        istft(spectrogram.complex[:-1], 4096)


def test_deterministic():
    x = np.random.default_rng(3).standard_normal(5000)
    np.testing.assert_array_equal(stft(x).complex, stft(x).complex)


def test_frame_times_follow_scipy_slice_convention():
    config = STFTConfig()
    spectrogram = stft(np.zeros(10_000), config)
    assert config.transform().p_min == -1
    np.testing.assert_array_equal(spectrogram.frame_centers[:4], [-512, 0, 512, 1024])
    np.testing.assert_allclose(
        spectrogram.times, spectrogram.frame_centers / config.sample_rate, atol=1e-15
    )
    assert spectrogram.times.size == spectrogram.complex.shape[1]


@pytest.mark.parametrize("config", CONFIGS)
def test_impulse_lands_in_the_column_centred_on_it(config):
    for position in (0, 3 * config.hop_length, 7 * config.hop_length + 5):
        x = np.zeros(20 * config.hop_length + config.n_fft)
        x[position] = 1.0
        spectrogram = stft(x, config)
        dc = spectrogram.magnitude[0]
        column = int(np.argmax(dc))
        nearest = np.argmin(np.abs(spectrogram.frame_centers - position))
        assert column == nearest
        assert abs(spectrogram.frame_centers[column] - position) <= config.hop_length // 2


def test_default_impulse_at_zero_matches_reported_dc_profile():
    x = np.zeros(8192)
    x[0] = 1.0
    dc = stft(x).magnitude[0, :4]
    np.testing.assert_allclose(dc, [0.5, 1.0, 0.5, 0.0], atol=1e-12)
