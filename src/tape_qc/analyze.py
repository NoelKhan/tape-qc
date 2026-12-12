"""Run every measurement on a take and rate it against a preset."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Optional

from . import audio, checks, media, video
from .brief import Brief


@dataclass
class Result:
    tape: str
    preset: str
    preset_about: str
    overall: str
    checks: List[checks.Check]
    measurements: dict
    probe: dict
    speech: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["checks"] = [asdict(c) for c in self.checks]
        return d


def analyze(path: Path, brief: Brief, preset: Optional[str] = None, frame_every: float = 0.5) -> Result:
    path = Path(path)
    name = preset or brief.preset
    spec = checks.preset(name, brief.overrides)
    pr = media.probe(path)
    out: List[checks.Check] = []
    m: dict = {}

    if pr.has_audio:
        loud = audio.ebur128(path)
        x = media.decode_audio(path)
        events, frac = audio.clipping(x)
        floor = audio.noise_floor(x)
        hum_level, mains = audio.hum(x)
        first, last = audio.speech_bounds(path, pr.duration)
        m.update(
            integrated_lufs=loud.integrated,
            lra=loud.lra,
            true_peak_dbtp=loud.true_peak,
            clip_events=events,
            clip_fraction=frac,
            noise_floor_dbfs=floor,
            hum_dbfs=hum_level,
            mains_hz=mains,
            first_sound=first,
            last_sound=last,
        )
        out.append(checks.rate("loudness", _finite(loud.integrated), spec, "LRA %s LU" % _fmt(loud.lra)))
        out.append(checks.rate("true_peak", _finite(loud.true_peak), spec))
        out.append(checks.rate("clipping", float(events), spec, "%.3f%% of samples at full scale" % (frac * 100)))
        out.append(checks.rate("noise_floor", floor if floor != float("-inf") else -120.0, spec))
        hum_detail = "%d Hz mains" % mains if mains else "no hum above the room noise"
        out.append(checks.rate("hum", hum_level if mains else -120.0, spec, hum_detail))
        dead = first + (pr.duration - last)
        out.append(
            checks.rate(
                "dead_air",
                dead,
                spec,
                "%.1fs before the first sound, %.1fs after the last" % (first, pr.duration - last),
            )
        )
    else:
        for cid in ("loudness", "true_peak", "clipping", "noise_floor", "hum", "dead_air"):
            out.append(checks.rate(cid, None, spec, "no audio stream"))

    frames = media.sample_frames(path, every=frame_every)
    exp = video.exposure(frames)
    fr = video.framing(frames)
    m.update(
        black_clip_pct=exp.black_clip_pct,
        white_clip_pct=exp.white_clip_pct,
        mean_luma=exp.mean_luma,
        frames_sampled=fr.frames,
        face_found_pct=fr.face_found_pct,
        headroom_pct=fr.headroom_pct,
        offset_pct=fr.offset_pct,
        face_height_pct=fr.face_height_pct,
    )
    out.append(checks.rate("black_clip", exp.black_clip_pct, spec, "mean luma %.0f/255" % exp.mean_luma))
    out.append(checks.rate("white_clip", exp.white_clip_pct, spec))
    out.append(
        checks.rate("face_found", fr.face_found_pct, spec, "%d of %d sampled frames" % (fr.with_face, fr.frames))
    )
    no_face = "no face detected" if fr.with_face == 0 else ""
    side = "" if fr.offset_pct is None else ("right" if fr.offset_pct > 0 else "left")
    out.append(
        checks.rate("headroom", fr.headroom_pct, spec, no_face or "face is %.0f%% of frame height" % fr.face_height_pct)
    )
    out.append(checks.rate("centring", fr.offset_pct, spec, no_face or "face sits %s of centre" % side))

    out.append(checks.duration_check(pr.duration, brief.min_seconds, brief.max_seconds))
    out.append(checks.size_check(pr.size_bytes, brief.max_size_mb))

    return Result(
        tape=path.name,
        preset=name,
        preset_about=checks.PRESETS[name]["about"],
        overall=checks.overall(out),
        checks=out,
        measurements=m,
        probe={k: (str(v) if isinstance(v, Path) else v) for k, v in asdict(pr).items()},
    )


def _finite(v: Optional[float]) -> Optional[float]:
    if v is None:
        return None
    return -120.0 if v == float("-inf") else v


def _fmt(v: Optional[float]) -> str:
    return "–" if v is None else "%.1f" % v
