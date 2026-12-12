"""Picture measurements: black/white clipping and face-based framing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np

# Head top sits roughly 0.3 face-box heights above the Haar box (the box starts near the brow).
HEAD_ABOVE_BOX = 0.3


def luma(frames: np.ndarray) -> np.ndarray:
    f = frames.astype(np.float32)
    return 0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]


@dataclass
class Exposure:
    black_clip_pct: float  # % of pixels crushed to black (luma <= 4 of 255), averaged over frames
    white_clip_pct: float  # % of pixels blown to white (luma >= 251)
    mean_luma: float  # 0-255


def exposure(frames: np.ndarray) -> Exposure:
    y = luma(frames)
    return Exposure(
        black_clip_pct=float((y <= 4).mean() * 100),
        white_clip_pct=float((y >= 251).mean() * 100),
        mean_luma=float(y.mean()),
    )


@dataclass
class Framing:
    frames: int
    with_face: int
    face_found_pct: float
    headroom_pct: Optional[float]  # space above the head as % of frame height; negative = head cropped
    offset_pct: Optional[float]  # face centre minus frame centre, % of frame width (+ = right)
    face_height_pct: Optional[float]  # face box height as % of frame height (shot size)
    box: Optional[tuple]  # median (x, y, w, h) in sampled-frame pixels


_cascade = None


def _detector():
    global _cascade
    if _cascade is None:
        _cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        if _cascade.empty():
            raise RuntimeError("OpenCV face cascade missing (opencv-python-headless 4.x bundles it; 5.x does not)")
    return _cascade


def framing(frames: np.ndarray) -> Framing:
    det = _detector()
    n, h, w = frames.shape[:3]
    boxes = []
    for f in frames:
        g = cv2.equalizeHist(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY))
        found = det.detectMultiScale(g, scaleFactor=1.1, minNeighbors=5, minSize=(max(24, h // 12),) * 2)
        if len(found):
            boxes.append(max(found, key=lambda b: b[2] * b[3]))
    if not boxes:
        return Framing(n, 0, 0.0, None, None, None, None)
    bx, by, bw, bh = (float(v) for v in np.median(np.array(boxes, dtype=float), axis=0))
    head_top = by - HEAD_ABOVE_BOX * bh
    return Framing(
        frames=n,
        with_face=len(boxes),
        face_found_pct=100.0 * len(boxes) / n,
        headroom_pct=100.0 * head_top / h,
        offset_pct=100.0 * ((bx + bw / 2) - w / 2) / w,
        face_height_pct=100.0 * bh / h,
        box=(bx, by, bw, bh),
    )
