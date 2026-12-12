"""The casting brief: duration limits, naming convention, size cap, slate text and preset."""

from __future__ import annotations

import datetime as _dt
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import yaml

DEFAULT_NAMING = "{last}_{first}_{role}_{project}"


@dataclass
class Brief:
    project: str = ""
    role: str = ""
    first: str = ""
    last: str = ""
    take: int = 1
    preset: str = "naturalistic"
    max_seconds: Optional[float] = None
    min_seconds: Optional[float] = None
    max_size_mb: Optional[float] = None
    naming: str = DEFAULT_NAMING
    slate_lines: List[str] = field(default_factory=list)
    slate_seconds: float = 3.0
    target_lufs: float = -16.0
    target_true_peak: float = -1.5
    pad_seconds: float = 0.4
    overrides: Dict[str, dict] = field(default_factory=dict)

    def fields(self) -> Dict[str, str]:
        return {
            "first": self.first,
            "last": self.last,
            "role": self.role,
            "project": self.project,
            "take": str(self.take),
            "date": _dt.date.today().isoformat(),
        }

    def filename(self, ext: str = ".mp4") -> str:
        try:
            name = self.naming.format(**self.fields())
        except KeyError as e:
            raise ValueError("naming uses unknown field %s; use first, last, role, project, take, date" % e)
        name = re.sub(r"[^\w.\-]+", "_", name).strip("_.") or "tape"
        return re.sub(r"_+", "_", name) + ext

    def slate(self) -> List[str]:
        if self.slate_lines:
            return self.slate_lines
        lines = [" ".join(p for p in (self.first, self.last) if p)]
        if self.role:
            lines.append("Role: " + self.role)
        if self.project:
            lines.append(self.project)
        return [x for x in lines if x]


def load(path: Optional[Path]) -> Brief:
    if path is None:
        return Brief()
    data = yaml.safe_load(Path(path).read_text()) or {}
    if not isinstance(data, dict):
        raise ValueError("brief must be a YAML mapping")
    actor = data.get("actor") or {}
    slate = data.get("slate") or {}
    pkg = data.get("package") or {}
    b = Brief(
        project=str(data.get("project", "")),
        role=str(data.get("role", "")),
        first=str(actor.get("first", data.get("first", ""))),
        last=str(actor.get("last", data.get("last", ""))),
        take=int(data.get("take", 1)),
        preset=str(data.get("preset", "naturalistic")),
        max_seconds=_num(data.get("max_seconds")),
        min_seconds=_num(data.get("min_seconds")),
        max_size_mb=_num(data.get("max_size_mb")),
        naming=str(data.get("naming", DEFAULT_NAMING)),
        slate_lines=[str(x) for x in slate.get("lines", [])],
        slate_seconds=float(slate.get("seconds", 3.0)),
        target_lufs=float(pkg.get("target_lufs", -16.0)),
        target_true_peak=float(pkg.get("true_peak", -1.5)),
        pad_seconds=float(pkg.get("pad_seconds", 0.4)),
        overrides=dict(data.get("thresholds") or {}),
    )
    return b


def _num(v) -> Optional[float]:
    return None if v is None else float(v)
