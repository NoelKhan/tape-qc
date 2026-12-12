"""Deterministic defect fixtures: a drawn face over a plain set, speech-like audio, muxed by ffmpeg.

Nothing here is committed as media; tests and CI regenerate the clips in a temp folder in a
few seconds. Every signal uses a fixed seed, so measurements are repeatable.
"""

from __future__ import annotations

import wave
from pathlib import Path
from typing import Dict

import cv2
import numpy as np

from .media import ffmpeg, run

W, H, FPS, RATE = 640, 360, 12, 48000

KINDS: Dict[str, dict] = {
    "good": {},
    "quiet": {"speech_db": -44},
    "clipped": {"gain": 6.0},
    "hummy": {"hum_db": -42},
    "noisy": {"room_db": -38},
    "offcentre": {"face_x": 0.2},
    "noface": {"face": False},
    "lowkey": {"black_frac": 0.26},
    "blown": {"white_frac": 0.12},
    "long": {"seconds": 12.0},
    "silent": {"speech_db": None},
}


def draw_face(img: np.ndarray, cx: int, cy: int, s: int) -> None:
    cv2.ellipse(img, (cx, cy - int(s * 0.35)), (int(s * 0.44), int(s * 0.25)), 0, 180, 360, (40, 30, 30), -1)
    cv2.ellipse(img, (cx, cy), (int(s * 0.42), int(s * 0.55)), 0, 0, 360, (200, 170, 150), -1)
    for dx in (-1, 1):
        ex, ey = cx + int(dx * s * 0.17), cy - int(s * 0.1)
        cv2.ellipse(img, (ex, ey), (int(s * 0.08), int(s * 0.04)), 0, 0, 360, (40, 40, 40), -1)
        cv2.rectangle(
            img, (ex - int(s * 0.1), ey - int(s * 0.11)), (ex + int(s * 0.1), ey - int(s * 0.08)), (60, 50, 50), -1
        )
    cv2.ellipse(img, (cx, cy + int(s * 0.08)), (int(s * 0.04), int(s * 0.1)), 0, 0, 360, (170, 140, 120), -1)
    cv2.ellipse(img, (cx, cy + int(s * 0.28)), (int(s * 0.13), int(s * 0.035)), 0, 0, 360, (110, 60, 60), -1)


def frame(face: bool = True, face_x: float = 0.5, black_frac: float = 0.0, white_frac: float = 0.0) -> np.ndarray:
    """RGB frame: grey set, optional black or white side panels, a mid close-up face."""
    img = np.full((H, W, 3), 105, np.uint8)
    img[:, :, 2] = 115  # slightly warm-neutral background
    if black_frac:
        img[:, : int(W * black_frac)] = 0
    if white_frac:
        img[:, W - int(W * white_frac) :] = 255
    if face:
        draw_face(img, int(W * face_x), 175, 170)
    return cv2.GaussianBlur(img, (5, 5), 0)


def speech(seconds: float, rng: np.random.Generator, lead: float = 1.0, tail: float = 1.0) -> np.ndarray:
    """Voiced, syllable-modulated tone with phrase gaps; unit RMS while speaking."""
    n = int(seconds * RATE)
    t = np.arange(n) / RATE
    f0 = 140 + 15 * np.sin(2 * np.pi * 0.7 * t)
    phase = 2 * np.pi * np.cumsum(f0) / RATE
    voiced = sum(np.sin(k * phase) / k for k in range(1, 12))
    breath = np.convolve(rng.standard_normal(n), np.ones(8) / 8, mode="same") * 0.3
    syll = 0.5 * (1 + np.sin(2 * np.pi * 4.0 * t)) ** 1.5
    env = np.zeros(n)
    s = lead
    while s < seconds - tail - 0.5:  # phrases of 1.2-2.0 s with 0.4 s gaps
        d = 1.2 + 0.8 * rng.random()
        e = min(s + d, seconds - tail)
        a, b = int(s * RATE), int(e * RATE)
        env[a:b] = np.hanning(b - a) ** 0.2
        s = e + 0.4
    x = (voiced + breath) * syll * env
    speaking = env > 0
    return x / (np.sqrt(np.mean(x[speaking] ** 2)) or 1.0)


def soundtrack(seconds: float, speech_db=-20.0, gain: float = 1.0, hum_db=None, room_db: float = -78.0) -> np.ndarray:
    rng = np.random.default_rng(1234)
    n = int(seconds * RATE)
    x = np.zeros(n)
    if speech_db is not None:
        x += speech(seconds, rng) * 10 ** (speech_db / 20)
    x += rng.standard_normal(n) * 10 ** (room_db / 20)
    if hum_db is not None:
        t = np.arange(n) / RATE
        h = sum(np.sin(2 * np.pi * 50 * k * t) / k for k in (1, 2, 3))
        x += h / np.sqrt(np.mean(h**2)) * 10 ** (hum_db / 20)
    return np.clip(x * gain, -1.0, 1.0)


def write_wav(x: np.ndarray, path: Path) -> None:
    pcm = np.round(x * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())


def make(kind: str, out_dir: Path) -> Path:
    spec = dict(KINDS[kind])
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / ("%s.mov" % kind)
    if out.exists():
        return out
    seconds = spec.pop("seconds", 6.0)
    img = frame(
        spec.pop("face", True), spec.pop("face_x", 0.5), spec.pop("black_frac", 0.0), spec.pop("white_frac", 0.0)
    )
    png, wav = out_dir / (".%s.png" % kind), out_dir / (".%s.wav" % kind)
    cv2.imwrite(str(png), cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    write_wav(soundtrack(seconds, **spec), wav)
    run(
        ffmpeg(
            "-v",
            "error",
            "-loop",
            "1",
            "-framerate",
            str(FPS),
            "-t",
            str(seconds),
            "-i",
            str(png),
            "-i",
            str(wav),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "pcm_s16le",
            "-shortest",
            "-y",
            str(out),
        )
    )
    png.unlink()
    wav.unlink()
    return out


def make_all(out_dir: Path) -> Dict[str, Path]:
    return {k: make(k, out_dir) for k in KINDS}


if __name__ == "__main__":
    import sys

    for k, p in make_all(Path(sys.argv[1] if len(sys.argv) > 1 else ".data/fixtures")).items():
        print(k, p)
