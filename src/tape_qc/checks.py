"""Named threshold presets and the red/amber/green evaluation.

Every threshold is visible here and printed in the report with its reason, so a deliberate
low-key look gets an explained amber, never a hidden fail. A brief can override any band.
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

Range = Tuple[Optional[float], Optional[float]]

# home-studio-app library topics (src/content/library.json), linked by slug.
ADVICE = {
    "audio": [("video-audio", "Video Audio"), ("audio-recording", "Audio Recording")],
    "room": [("audio-recording", "Audio Recording")],
    "light": [("video-lighting", "Video Lighting"), ("exposure", "Exposure values")],
    "framing": [("video-composition", "Video Composition")],
    "export": [("video-export", "Video Export")],
}

BASE: Dict[str, dict] = {
    "loudness": {
        "label": "Loudness (integrated)",
        "unit": "LUFS",
        "green": (-26, -14),
        "amber": (-32, -11),
        "why": "How loud the take feels overall (EBU R128). Casting sites play files at whatever "
        "volume they arrive; very quiet tapes make readers lean in, very loud ones get turned down. "
        "--package normalises to the brief's target, so amber here is fixable.",
        "fix": "Move the mic closer or raise input gain; --package will normalise the rest.",
        "advice": "audio",
    },
    "true_peak": {
        "label": "True peak",
        "unit": "dBTP",
        "green": (None, -1.0),
        "amber": (None, 0.0),
        "why": "The highest inter-sample peak. Above 0 dBTP it will distort after the casting "
        "site re-encodes; -1 dBTP leaves headroom.",
        "fix": "Lower input gain for the loudest moments; --package limits peaks to the target.",
        "advice": "audio",
    },
    "clipping": {
        "label": "Audio clipping",
        "unit": "events",
        "green": (None, 0),
        "amber": (None, 3),
        "why": "Runs of samples stuck at full scale. Clipping is baked in: normalising afterwards "
        "cannot remove the distortion.",
        "fix": "Re-record with lower gain or the mic further back for shouted lines.",
        "advice": "audio",
    },
    "noise_floor": {
        "label": "Noise floor",
        "unit": "dBFS",
        "green": (None, -55),
        "amber": (None, -45),
        "why": "What the room sounds like between lines (10th percentile of 50 ms levels). "
        "Fans, traffic and fridges become obvious once the take is normalised up.",
        "fix": "Switch off fans and fridges, add soft furnishings, get the mic closer.",
        "advice": "room",
    },
    "hum": {
        "label": "Mains hum",
        "unit": "dBFS",
        "green": (None, -65),
        "amber": (None, -55),
        "why": "50/60 Hz hum and its harmonics in the quiet parts, counted only when it stands "
        "10 dB above the surrounding spectrum. Usually a ground loop or a dimmer.",
        "fix": "Run the mic or interface from a different socket, avoid dimmers, use balanced cables.",
        "advice": "room",
    },
    "black_clip": {
        "label": "Crushed blacks",
        "unit": "% of pixels",
        "green": (None, 15),
        "amber": (None, 35),
        "why": "Pixels at pure black. Naturalistic and low-key looks keep dark backgrounds on "
        "purpose, so only large areas warn; check the face itself still has detail.",
        "fix": "Add fill or raise exposure if the face falls into shadow.",
        "advice": "light",
    },
    "white_clip": {
        "label": "Blown highlights",
        "unit": "% of pixels",
        "green": (None, 1),
        "amber": (None, 3),
        "why": "Pixels at pure white have no detail left. Small specular highlights are fine; "
        "a blown forehead or window is not.",
        "fix": "Lower exposure, diffuse the key or move away from the window.",
        "advice": "light",
    },
    "face_found": {
        "label": "Face visible",
        "unit": "% of frames",
        "green": (80, None),
        "amber": (40, None),
        "why": "Share of sampled frames where a frontal face was detected. The detector misses "
        "profiles and very dark faces, so amber means check by eye.",
        "fix": "Face the lens and light the face.",
        "advice": "framing",
    },
    "headroom": {
        "label": "Headroom",
        "unit": "% of height",
        "green": (2, 15),
        "amber": (-8, 25),
        "why": "Space between the top of the head and the frame edge (estimated from the face). "
        "A slight crop is common in close-ups; lots of empty space above reads as amateur.",
        "fix": "Tilt the camera down or raise it so the eyes sit near the upper third.",
        "advice": "framing",
    },
    "centring": {
        "label": "Centring",
        "unit": "% off centre",
        "green": (None, 8),
        "amber": (None, 15),
        "why": "How far the face sits from the horizontal centre. Self-tapes are usually framed "
        "centrally unless the brief says otherwise.",
        "fix": "Re-centre the camera on your eyeline.",
        "advice": "framing",
        "absolute": True,
    },
    "dead_air": {
        "label": "Dead air (head + tail)",
        "unit": "s",
        "green": (None, 3),
        "amber": (None, None),
        "why": "Silence before the first line and after the last. --package trims it.",
        "fix": "Run --package, or trim in an editor.",
        "advice": "export",
    },
}

PRESETS: Dict[str, dict] = {
    "naturalistic": {
        "about": "Drama and low-key looks: dark backgrounds and moody shadows are allowed; "
        "highlights and audio are held to the usual standard.",
        "bands": {},
    },
    "bright": {
        "about": "Comedy, commercials and high-key looks: the picture should be even and open, "
        "so crushed blacks warn early and a little more highlight clipping is tolerated.",
        "bands": {
            "black_clip": {"green": (None, 3), "amber": (None, 10)},
            "white_clip": {"green": (None, 2), "amber": (None, 6)},
        },
    },
}


def preset(name: str, overrides: Optional[Dict[str, dict]] = None) -> Dict[str, dict]:
    if name not in PRESETS:
        raise ValueError("unknown preset %r; choose %s" % (name, ", ".join(PRESETS)))
    out = copy.deepcopy(BASE)
    for src in (PRESETS[name]["bands"], overrides or {}):
        for cid, band in src.items():
            if cid not in out:
                raise ValueError("unknown check in thresholds: %s" % cid)
            out[cid].update({k: tuple(v) if isinstance(v, list) else v for k, v in band.items()})
    return out


@dataclass
class Check:
    id: str
    label: str
    status: str  # green | amber | red | skip
    value: Optional[float]
    unit: str
    detail: str
    why: str = ""
    fix: str = ""
    band: str = ""
    advice: List[Tuple[str, str]] = field(default_factory=list)


def _inside(v: float, r: Range) -> bool:
    lo, hi = r
    return (lo is None or v >= lo) and (hi is None or v <= hi)


def _band_text(d: dict) -> str:
    def fmt(r: Range) -> str:
        lo, hi = r
        if lo is None and hi is None:
            return "any"
        if lo is None:
            return "≤ %g" % hi
        if hi is None:
            return "≥ %g" % lo
        return "%g to %g" % (lo, hi)

    return "green %s, amber %s %s" % (fmt(d["green"]), fmt(d["amber"]), d["unit"])


def rate(cid: str, value: Optional[float], spec: Dict[str, dict], detail: str = "") -> Check:
    d = spec[cid]
    adv = ADVICE.get(d.get("advice", ""), [])
    common = dict(id=cid, label=d["label"], unit=d["unit"], why=d["why"], fix=d["fix"], band=_band_text(d), advice=adv)
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return Check(status="skip", value=None, detail=detail or "not measured", **common)
    v = abs(value) if d.get("absolute") else value
    if _inside(v, d["green"]):
        status = "green"
    elif _inside(v, d["amber"]):
        status = "amber"
    else:
        status = "red"
    return Check(status=status, value=value, detail=detail, **common)


def duration_check(seconds: float, lo: Optional[float], hi: Optional[float]) -> Check:
    common = dict(
        id="duration",
        label="Duration",
        unit="s",
        value=seconds,
        advice=ADVICE["export"],
        why="Length against the brief. Over the limit is the most common reason a tape is skipped.",
        fix="Cut to the brief, or run --package to trim dead air.",
    )
    limits = " / ".join(x for x in ("min %gs" % lo if lo else "", "max %gs" % hi if hi else "") if x)
    common["band"] = limits or "no limit in the brief"
    if hi is not None and seconds > hi:
        return Check(status="red", detail="%.1fs over the %gs limit" % (seconds - hi, hi), **common)
    if lo is not None and seconds < lo:
        return Check(status="amber", detail="%.1fs short of the %gs minimum" % (lo - seconds, lo), **common)
    return Check(
        status="green" if (lo or hi) else "skip", detail="" if (lo or hi) else "no limit in the brief", **common
    )


def size_check(size_bytes: int, cap_mb: Optional[float]) -> Check:
    mb = size_bytes / 1e6
    common = dict(
        id="size",
        label="File size",
        unit="MB",
        value=mb,
        advice=ADVICE["export"],
        why="Upload limits on casting platforms. --package re-encodes under the cap.",
        fix="Run --package.",
        band="max %g MB" % cap_mb if cap_mb else "no cap in the brief",
    )
    if not cap_mb:
        return Check(status="skip", detail="no cap in the brief", **common)
    return Check(status="green" if mb <= cap_mb else "amber", detail="", **common)


def overall(checks: List[Check]) -> str:
    st = {c.status for c in checks}
    return "red" if "red" in st else "amber" if "amber" in st else "green"
