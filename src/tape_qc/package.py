"""--package: slate card, dead-air trim, two-pass loudnorm, rename, size-capped two-pass encode."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import List, Optional

import cv2
import numpy as np

from . import audio, media
from .brief import Brief

AUDIO_KBPS = 128
MAX_VIDEO_KBPS = 8000  # no point inflating a small take to fill the cap


def slate_png(lines: List[str], width: int, height: int, path: Path) -> Path:
    """Plain slate card drawn with OpenCV (ffmpeg builds often lack drawtext/freetype)."""
    img = np.full((height, width, 3), 24, np.uint8)
    font = cv2.FONT_HERSHEY_DUPLEX
    scale = height / 720 * 1.6
    thick = max(1, int(round(scale * 2)))
    sizes = [cv2.getTextSize(t, font, scale * (1.25 if i == 0 else 1.0), thick)[0] for i, t in enumerate(lines)]
    gap = int(28 * height / 720)
    total = sum(h for _, h in sizes) + gap * (len(lines) - 1)
    y = (height - total) // 2
    for i, (t, (w, h)) in enumerate(zip(lines, sizes)):
        y += h
        s = scale * (1.25 if i == 0 else 1.0)
        cv2.putText(img, t, ((width - w) // 2, y), font, s, (235, 235, 235), thick, cv2.LINE_AA)
        y += gap
    cv2.imwrite(str(path), img)
    return path


def _graph(w: int, h: int, fps: float, ln: Optional[dict], brief: Brief, with_audio: bool) -> str:
    v = (
        "[0:v]scale=%d:%d,setsar=1,fps=%g,format=yuv420p[sv];"
        "[2:v]scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2,"
        "setsar=1,fps=%g,format=yuv420p[tv];" % (w, h, fps, w, h, w, h, fps)
    )
    if not with_audio:
        return v + "[sv][tv]concat=n=2:v=1:a=0[v]"
    norm = (
        "loudnorm=I=%g:TP=%g:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:"
        "measured_thresh=%s:offset=%s:linear=true"
        % (
            brief.target_lufs,
            brief.target_true_peak,
            ln["input_i"],
            ln["input_tp"],
            ln["input_lra"],
            ln["input_thresh"],
            ln["target_offset"],
        )
    )
    return v + (
        "[2:a]%s,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[ta];"
        "[1:a]aformat=sample_fmts=fltp:channel_layouts=stereo[sa];"
        "[sv][sa][tv][ta]concat=n=2:v=1:a=1[v][a]" % norm
    )


def video_kbps(cap_mb: float, seconds: float, safety: float = 0.94) -> int:
    total = cap_mb * 1e6 * 8 * safety / seconds / 1000
    return int(max(50, min(MAX_VIDEO_KBPS, total - AUDIO_KBPS)))


def package(path: Path, brief: Brief, out_dir: Path) -> dict:
    path = Path(path)
    pr = media.probe(path)
    if not pr.has_audio:
        raise media.MediaError("--package needs an audio track")
    first, last = audio.speech_bounds(path, pr.duration)
    start = max(0.0, first - brief.pad_seconds)
    end = min(pr.duration, last + brief.pad_seconds)
    seg = end - start
    ln = audio.loudnorm_measure(path, brief.target_lufs, brief.target_true_peak, ss=start, to=end)

    w, h = pr.width - pr.width % 2, pr.height - pr.height % 2
    fps = round(pr.fps, 3) if pr.fps and pr.fps < 121 else 25.0
    lines = brief.slate()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / brief.filename(".mp4")
    total = brief.slate_seconds + seg

    with tempfile.TemporaryDirectory(dir=out_dir, prefix=".pkg-") as tmp:
        card = slate_png(lines or [out.stem], w, h, Path(tmp) / "slate.png")
        inputs = [
            "-loop",
            "1",
            "-framerate",
            str(fps),
            "-t",
            "%.3f" % brief.slate_seconds,
            "-i",
            str(card),
            "-f",
            "lavfi",
            "-t",
            "%.3f" % brief.slate_seconds,
            "-i",
            "anullsrc=r=48000:cl=stereo",
            "-ss",
            "%.3f" % start,
            "-t",
            "%.3f" % seg,
            "-i",
            str(path),
        ]
        x264 = ["-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p"]
        audio_out = ["-map", "[a]", "-c:a", "aac", "-b:a", "%dk" % AUDIO_KBPS, "-ar", "48000"]
        final = ["-movflags", "+faststart", "-y", str(out)]
        kbps = None
        if brief.max_size_mb:
            kbps = video_kbps(brief.max_size_mb, total)
            for attempt in range(2):
                passlog = str(Path(tmp) / "x264")
                rate = ["-b:v", "%dk" % kbps, "-maxrate", "%dk" % int(kbps * 1.5), "-bufsize", "%dk" % (kbps * 2)]
                media.run(
                    media.ffmpeg(
                        *inputs,
                        "-filter_complex",
                        _graph(w, h, fps, None, brief, False),
                        "-map",
                        "[v]",
                        *x264,
                        *rate,
                        "-pass",
                        "1",
                        "-passlogfile",
                        passlog,
                        "-an",
                        "-f",
                        "null",
                        "-",
                    )
                )
                media.run(
                    media.ffmpeg(
                        *inputs,
                        "-filter_complex",
                        _graph(w, h, fps, ln, brief, True),
                        "-map",
                        "[v]",
                        *x264,
                        *rate,
                        "-pass",
                        "2",
                        "-passlogfile",
                        passlog,
                        *audio_out,
                        *final,
                    )
                )
                if out.stat().st_size <= brief.max_size_mb * 1e6:
                    break
                kbps = int(kbps * 0.85)
        else:
            media.run(
                media.ffmpeg(
                    *inputs,
                    "-filter_complex",
                    _graph(w, h, fps, ln, brief, True),
                    "-map",
                    "[v]",
                    *x264,
                    "-crf",
                    "20",
                    *audio_out,
                    *final,
                )
            )

    after = audio.ebur128(out)
    op = media.probe(out)
    return {
        "output": str(out),
        "name": out.name,
        "trim_start": start,
        "trim_end": end,
        "slate_seconds": brief.slate_seconds,
        "slate_lines": lines,
        "input_lufs": float(ln["input_i"]),
        "target_lufs": brief.target_lufs,
        "output_lufs": after.integrated,
        "output_true_peak": after.true_peak,
        "video_kbps": kbps,
        "size_mb": op.size_bytes / 1e6,
        "cap_mb": brief.max_size_mb,
        "duration": op.duration,
        "under_cap": (op.size_bytes <= brief.max_size_mb * 1e6) if brief.max_size_mb else None,
    }
