"""Tempo and beat-grid detection using only NumPy.

1. Spectral flux turns audio into an "onset strength" curve.
2. Autocorrelation proposes a beat period.
3. A grid search refines period and phase so the grid sits on real onsets.
"""
from dataclasses import dataclass

import numpy as np

from . import ffmpeg

SAMPLE_RATE = 22050
N_FFT = 1024
HOP = 256


@dataclass
class BeatGrid:
    period: float        # seconds per beat
    first: float         # time of the first beat in the song, seconds
    onsets: np.ndarray   # detected onset times, used for snapping

    @property
    def bpm(self):
        return 60.0 / self.period

    def time(self, beat, tolerance=0.05):
        """Time of a beat, snapped to a real onset when one is within tolerance."""
        ideal = self.first + beat * self.period
        if len(self.onsets):
            nearest = self.onsets[np.argmin(np.abs(self.onsets - ideal))]
            if abs(nearest - ideal) < tolerance:
                return float(nearest)
        return ideal


def load_audio(path):
    raw = ffmpeg.run(["-i", path, "-vn", "-ac", "1", "-ar", SAMPLE_RATE, "-f", "s16le", "-"], capture=True)
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768


def onset_strength(audio):
    frames = (len(audio) - N_FFT) // HOP
    if frames < 100:
        raise ValueError("audio is too short to find a beat (need at least ~1.2 s)")
    index = np.arange(N_FFT)[None, :] + HOP * np.arange(frames)[:, None]
    spectrum = np.log1p(30 * np.abs(np.fft.rfft(audio[index] * np.hanning(N_FFT), axis=1)))
    flux = np.concatenate([[0], np.maximum(np.diff(spectrum, axis=0), 0).sum(axis=1)])
    return np.arange(frames) * HOP / SAMPLE_RATE, flux


def pick_onsets(times, flux):
    threshold = np.percentile(flux, 85)
    peaks = [times[i] for i in range(8, len(flux) - 8)
             if flux[i] > threshold and flux[i] == flux[i - 6:i + 7].max()]
    return np.array(peaks)


def estimate_period(times, flux, min_bpm=70, max_bpm=140):
    step = times[1] - times[0]
    signal = np.maximum(flux - np.convolve(flux, np.ones(43) / 43, "same"), 0)
    size = 2 ** int(np.ceil(np.log2(2 * len(signal))))
    spectrum = np.fft.rfft(signal, size)
    autocorr = np.fft.irfft(spectrum * np.conj(spectrum))[: len(signal)]
    low, high = int(60 / max_bpm / step), int(60 / min_bpm / step) + 1
    return (low + int(np.argmax(autocorr[low:high]))) * step


def fit_grid(times, flux, period, after=0.0, fixed_period=False):
    """Return the (period, first_beat) whose grid collects the most onset energy."""
    periods = [period] if fixed_period else np.arange(period * 0.98, period * 1.02, 0.0002)
    best = (-1.0, period, after)
    for candidate in periods:
        for first in np.arange(after, after + candidate, 0.004):
            grid = np.arange(first, times[-1], candidate)
            score = np.interp(grid, times, flux).mean()
            if score > best[0]:
                best = (score, float(candidate), float(first))
    return best[1], best[2]


def analyze(path, start=0.0, bpm=None):
    """Find the beat grid of a song, looking only at audio from `start` on."""
    times, flux = onset_strength(load_audio(path))
    onsets = pick_onsets(times, flux)
    later = onsets[onsets >= start]
    if not len(later):
        raise ValueError("no onsets found after start=%.2f in %s" % (start, path))
    after = max(start, float(later[0]) - 0.05)
    period = 60.0 / bpm if bpm else estimate_period(times, flux)
    period, first = fit_grid(times, flux, period, after, fixed_period=bool(bpm))
    return BeatGrid(period, first, onsets)
