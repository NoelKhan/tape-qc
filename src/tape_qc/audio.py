"""Audio measurements: EBU R128 via ffmpeg, clipping, noise floor and hum via numpy."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np

from .media import AUDIO_RATE, ffmpeg, run

CLIP_LEVEL = 0.989  # about -0.1 dBFS


def db(x: float) -> float:
    return 20 * math.log10(x) if x > 0 else float("-inf")


def _last_float(pattern: str, text: str) -> Optional[float]:
    m = re.findall(pattern, text)
    if not m:
        return None
    v = m[-1]
    return float("-inf") if v.strip().lower() in ("-inf", "-nan", "nan") else float(v)


@dataclass
class Loudness:
    integrated: Optional[float]  # LUFS
    lra: Optional[float]  # LU
    true_peak: Optional[float]  # dBTP


def ebur128(path: Path) -> Loudness:
    p = run(ffmpeg("-i", str(path), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"))
    text = p.stderr.decode("utf-8", "replace")
    summary = text[text.rfind("Summary:") :] if "Summary:" in text else text
    num = r"(-?inf|-?nan|-?\d+(?:\.\d+)?)"
    return Loudness(
        integrated=_last_float(r"I:\s+" + num + r" LUFS", summary),
        lra=_last_float(r"LRA:\s+" + num + r" LU", summary),
        true_peak=_last_float(r"Peak:\s+" + num + r" dBFS", summary),
    )


def loudnorm_measure(
    path: Path, target: float, tp: float, lra: float = 11.0, ss: float = 0.0, to: Optional[float] = None
) -> dict:
    """First loudnorm pass: returns ffmpeg's measured_* JSON."""
    args = ["-ss", "%.3f" % ss] + (["-to", "%.3f" % to] if to else []) + ["-i", str(path)]
    af = "loudnorm=I=%g:TP=%g:LRA=%g:print_format=json" % (target, tp, lra)
    p = run(ffmpeg(*args, "-vn", "-af", af, "-f", "null", "-"))
    text = p.stderr.decode("utf-8", "replace")
    blob = text[text.rfind("{") : text.rfind("}") + 1]
    return json.loads(blob)


def silences(path: Path, noise_db: float = -45.0, min_seconds: float = 0.5) -> List[Tuple[float, Optional[float]]]:
    p = run(
        ffmpeg("-i", str(path), "-vn", "-af", "silencedetect=n=%gdB:d=%g" % (noise_db, min_seconds), "-f", "null", "-")
    )
    text = p.stderr.decode("utf-8", "replace")
    out: List[Tuple[float, Optional[float]]] = []
    for kind, val in re.findall(r"silence_(start|end): (-?\d+(?:\.\d+)?)", text):
        if kind == "start":
            out.append((max(0.0, float(val)), None))
        elif out and out[-1][1] is None:
            out[-1] = (out[-1][0], float(val))
    return out


def speech_bounds(path: Path, duration: float, noise_db: float = -45.0) -> Tuple[float, float]:
    """(first sound, last sound) in seconds, from silencedetect."""
    start, end = 0.0, duration
    for s, e in silences(path, noise_db):
        e = duration if e is None else e
        if s <= 0.05:
            start = max(start, e)
        if e >= duration - 0.05:
            end = min(end, s)
    if end <= start:  # all silence
        return 0.0, duration
    return start, end


def clipping(x: np.ndarray) -> Tuple[int, float]:
    """(clipped events, fraction of samples at or over -0.1 dBFS). An event is a run of 2+ samples."""
    hot = np.abs(x) >= CLIP_LEVEL
    if not hot.any():
        return 0, 0.0
    edges = np.diff(np.concatenate(([0], hot.astype(np.int8), [0])))
    starts, ends = np.where(edges == 1)[0], np.where(edges == -1)[0]
    events = int(np.sum((ends - starts) >= 2))
    return events, float(hot.mean())


def noise_floor(x: np.ndarray, rate: int = AUDIO_RATE, window: float = 0.05) -> float:
    """10th percentile of 50 ms RMS levels, in dBFS RMS: what the room sounds like between lines."""
    n = int(rate * window)
    k = len(x) // n
    if k == 0:
        return float("-inf")
    rms = np.sqrt(np.mean(x[: k * n].reshape(k, n) ** 2, axis=1))
    return db(float(np.percentile(rms, 10)))


def hum(x: np.ndarray, rate: int = AUDIO_RATE) -> Tuple[float, Optional[int]]:
    """(hum level in dBFS RMS, mains frequency) measured in the quietest half-seconds.

    Only windows within 6 dB of the quietest one count, so speech harmonics stay out. Sums the
    first four harmonics of 50 and 60 Hz (2 Hz bins); hum only counts when one of them stands
    at least 10 dB above the neighbouring spectrum, otherwise the level is -inf.
    """
    n = rate // 2
    k = len(x) // n
    if k == 0:
        return float("-inf"), None
    frames = x[: k * n].reshape(k, n)
    rms = np.sqrt(np.mean(frames**2, axis=1))
    quiet = frames[rms <= max(rms.min() * 2.0, 1e-9)]
    spec = np.mean(np.abs(np.fft.rfft(quiet, axis=1)) ** 2, axis=0)
    hz = rate / n
    best_level, best_f0 = float("-inf"), None
    for f0 in (50, 60):
        centres = [int(round(h * f0 / hz)) for h in range(1, 5)]
        bins = sorted({b for c in centres for b in (c - 1, c, c + 1)})
        mask = np.zeros(len(spec), bool)
        mask[bins] = True
        band = np.zeros(len(spec), bool)
        band[int(30 / hz) : int(500 / hz)] = True
        neighbours = float(np.median(spec[band & ~mask])) or 1e-30
        peaks = [float(spec[c - 1 : c + 2].max()) for c in centres]
        if max(peaks) < neighbours * 10:  # less than 10 dB above the floor around it
            continue
        level = db(math.sqrt(2 * float(spec[bins].sum())) / n)
        if level > best_level:
            best_level, best_f0 = level, f0
    return best_level, best_f0
