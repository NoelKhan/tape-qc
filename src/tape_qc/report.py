"""Terminal, JSON and Jinja HTML reports."""

from __future__ import annotations

import datetime as _dt
import json
import math
from pathlib import Path
from typing import Dict, Optional

from jinja2 import Environment, PackageLoader, select_autoescape

from .analyze import Result

ICON = {"green": "PASS", "amber": "WARN", "red": "FAIL", "skip": "SKIP"}
ANSI = {"green": "\033[32m", "amber": "\033[33m", "red": "\033[31m", "skip": "\033[90m"}


def value_text(value, unit: str) -> str:
    if value is None:
        return "–"
    if isinstance(value, float) and math.isinf(value):
        return "silent"
    if value <= -119:
        return "none"
    return ("%.1f" % value).rstrip("0").rstrip(".") + " " + unit


def terminal(res: Result, color: bool = True) -> str:
    def c(status: str, text: str) -> str:
        return ANSI[status] + text + "\033[0m" if color else text

    lines = ["tape-qc: %s  [preset %s]  %s" % (res.tape, res.preset, c(res.overall, res.overall.upper())), ""]
    width = max(len(ch.label) for ch in res.checks)
    for ch in res.checks:
        lines.append(
            "  %s  %-*s  %-18s %s"
            % (c(ch.status, ICON[ch.status]), width, ch.label, value_text(ch.value, ch.unit), ch.detail)
        )
    fixes = [ch for ch in res.checks if ch.status in ("red", "amber")]
    if fixes:
        lines += ["", "Fixes:"]
        lines += ["  - %s: %s" % (ch.label, ch.fix) for ch in fixes]
    return "\n".join(lines)


def load_coach(path: Optional[Path]) -> Optional[dict]:
    """Read a selftape-coach report.json (summary, notes, meta) for the HTML report."""
    if not path:
        return None
    data = json.loads(Path(path).read_text())
    s = data.get("summary") or {}
    counts = s.get("counts") or {}
    tiles = []
    if s.get("accuracy") is not None:
        tiles.append(("Accuracy", "%d%%" % round(s["accuracy"] * 100)))
    if s.get("median_wpm"):
        tiles.append(("Median pace", "%d wpm" % round(s["median_wpm"])))
    if s.get("longest_pause") is not None:
        tiles.append(("Longest pause", "%.1fs" % s["longest_pause"]))
    if counts:
        tiles.append(("Flags", str(sum(v for k, v in counts.items() if k != "held-beat"))))
    return {
        "role": (data.get("meta") or {}).get("role", ""),
        "tiles": tiles,
        "notes": [str(n) for n in data.get("notes") or []],
        "source": data.get("notes_source", ""),
        "file": Path(path).name,
    }


def html(res: Result, studio_url: str = "", coach: Optional[dict] = None, package: Optional[dict] = None) -> str:
    env = Environment(loader=PackageLoader("tape_qc", "templates"), autoescape=select_autoescape(["j2", "html"]))
    env.filters["val"] = lambda ch: value_text(ch.value, ch.unit)
    return env.get_template("report.html.j2").render(
        r=res,
        studio=studio_url.rstrip("/"),
        coach=coach,
        package=package,
        created=_dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
    )


def write(
    out_dir: Path, res: Result, studio_url: str = "", coach: Optional[dict] = None, package: Optional[dict] = None
) -> Dict[str, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {"json": out_dir / "report.json", "html": out_dir / "report.html"}
    data = res.to_dict()
    if package:
        data["package"] = package
    if coach:
        data["coach"] = coach
    paths["json"].write_text(json.dumps(_clean(data), indent=2, default=str))
    paths["html"].write_text(html(res, studio_url, coach, package))
    return paths


def _clean(o):
    """Strict JSON: -inf/nan become null."""
    if isinstance(o, float) and (math.isinf(o) or math.isnan(o)):
        return None
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    return o
