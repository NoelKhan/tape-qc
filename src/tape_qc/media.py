"""Thin wrappers around ffmpeg and ffprobe."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import numpy as np

AUDIO_RATE = 48000


class MediaError(RuntimeError):
    pass


def tool(name: str) -> str:
    env = os.environ.get("TAPE_QC_" + name.upper())
    path = env or shutil.which(name) or ("/usr/local/bin/" + name if Path("/usr/local/bin/" + name).exists() else None)
    if not path:
        raise MediaError("%s not found: install ffmpeg (brew install ffmpeg / apt-get install ffmpeg)" % name)
    return path


def run(args: List[str], capture: str = "stderr", stdin: Optional[bytes] = None) -> subprocess.CompletedProcess:
    """Run ffmpeg/ffprobe. capture='stderr' returns text logs; 'stdout' returns raw bytes."""
    p = subprocess.run(args, input=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        tail = p.stderr.decode("utf-8", "replace")[-1500:]
        raise MediaError("%s failed (%d):\n%s" % (Path(args[0]).name, p.returncode, tail))
    return p


def ffmpeg(*args: str) -> List[str]:
    return [tool("ffmpeg"), "-hide_banner", "-nostdin", *args]


@dataclass
class Probe:
    path: Path
    duration: float
    size_bytes: int
    width: int
    height: int
    fps: float
    vcodec: str
    has_audio: bool
    acodec: str
    sample_rate: int
    channels: int


def probe(path: Path) -> Probe:
    p = run([tool("ffprobe"), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)])
    data = json.loads(p.stdout)
    v = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    if v is None:
        raise MediaError("%s has no video stream" % path)
    num, _, den = (v.get("avg_frame_rate") or "0/1").partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 0.0
    fmt = data.get("format", {})
    return Probe(
        path=Path(path),
        duration=float(fmt.get("duration") or v.get("duration") or 0.0),
        size_bytes=int(fmt.get("size") or Path(path).stat().st_size),
        width=int(v.get("width", 0)),
        height=int(v.get("height", 0)),
        fps=fps,
        vcodec=v.get("codec_name", ""),
        has_audio=a is not None,
        acodec=(a or {}).get("codec_name", ""),
        sample_rate=int((a or {}).get("sample_rate") or 0),
        channels=int((a or {}).get("channels") or 0),
    )


def decode_audio(path: Path, rate: int = AUDIO_RATE) -> np.ndarray:
    """Mono float32 samples. Float output keeps overs (>1.0) so clipping stays visible."""
    p = run(
        ffmpeg("-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"),
        capture="stdout",
    )
    return np.frombuffer(p.stdout, dtype="<f4").astype(np.float64)


def sample_frames(path: Path, every: float = 0.5, width: int = 640) -> np.ndarray:
    """RGB frames, one every `every` seconds, scaled to `width` (full-range RGB)."""
    pr = probe(path)
    h = int(round(pr.height * width / pr.width / 2)) * 2 if pr.width else width
    vf = "fps=%g,scale=%d:%d:in_range=auto:out_range=full,format=rgb24" % (1.0 / every, width, h)
    p = run(ffmpeg("-v", "error", "-i", str(path), "-an", "-vf", vf, "-f", "rawvideo", "-"), capture="stdout")
    n = len(p.stdout) // (width * h * 3)
    if n == 0:
        raise MediaError("no frames decoded from %s" % path)
    return np.frombuffer(p.stdout[: n * width * h * 3], dtype=np.uint8).reshape(n, h, width, 3)
