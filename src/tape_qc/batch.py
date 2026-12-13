"""Batch mode: check every take in a folder and rank them on one page (the take board)."""

from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path
from typing import Dict, List, Optional

from jinja2 import Environment, PackageLoader, select_autoescape

from . import report
from .analyze import analyze
from .brief import Brief

VIDEO_EXT = (".mov", ".mp4", ".m4v", ".mkv", ".webm")


def takes_in(folder: Path) -> List[Path]:
    return sorted(p for p in Path(folder).iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXT)


def coach_for(take: Path, coach_dir: Optional[Path]) -> Optional[Path]:
    """selftape-coach report for a take: <dir>/<stem>.json or <dir>/<stem>/report.json."""
    if not coach_dir:
        return None
    for p in (Path(coach_dir) / (take.stem + ".json"), Path(coach_dir) / take.stem / "report.json"):
        if p.is_file():
            return p
    return None


def _coach_cols(path: Optional[Path]) -> dict:
    if not path:
        return {}
    data = json.loads(path.read_text())
    s = data.get("summary") or {}
    return {
        "accuracy": s.get("accuracy"),
        "wpm": s.get("median_wpm"),
        "missed": (s.get("counts") or {}).get("missed", 0),
        "notes": [str(n) for n in data.get("notes") or []],
    }


def rank_key(row: dict):
    """Fewest reds, then fewest ambers, then best line accuracy, then name."""
    acc = row["coach"].get("accuracy")
    return (row["reds"], row["ambers"], -(acc if acc is not None else -1), row["take"])


def run(
    folder: Path,
    brief: Brief,
    out_dir: Path,
    preset: Optional[str] = None,
    studio_url: str = "",
    coach_dir: Optional[Path] = None,
    package_best: bool = False,
) -> Dict:
    takes = takes_in(folder)
    if not takes:
        raise ValueError("no takes (%s) in %s" % (" ".join(VIDEO_EXT), folder))
    out_dir = Path(out_dir)
    rows = []
    for t in takes:
        res = analyze(t, brief, preset)
        cpath = coach_for(t, coach_dir)
        report.write(out_dir / t.stem, res, studio_url, report.load_coach(cpath))
        rows.append(
            {
                "take": t.name,
                "path": str(t),
                "report": "%s/report.html" % t.stem,
                "overall": res.overall,
                "reds": sum(c.status == "red" for c in res.checks),
                "ambers": sum(c.status == "amber" for c in res.checks),
                "checks": {
                    c.id: {"status": c.status, "label": c.label, "value": report.value_text(c.value, c.unit)}
                    for c in res.checks
                },
                "coach": _coach_cols(cpath),
            }
        )
    rows.sort(key=rank_key)
    columns = []
    for r in rows:
        for cid in r["checks"]:
            if cid not in columns:
                columns.append(cid)
    labels = {cid: r["checks"][cid]["label"] for r in rows for cid in r["checks"]}
    board = {
        "folder": str(folder),
        "best": rows[0]["take"],
        "columns": [{"id": c, "label": labels[c]} for c in columns],
        "takes": rows,
        "has_coach": any(r["coach"] for r in rows),
        "all_red": all(r["reds"] for r in rows),
    }
    if package_best:
        from .package import package

        board["package"] = package(Path(rows[0]["path"]), brief, out_dir / Path(rows[0]["take"]).stem)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "index.json").write_text(json.dumps(report._clean(board), indent=2, default=str))
    env = Environment(loader=PackageLoader("tape_qc", "templates"), autoescape=select_autoescape(["j2", "html"]))
    (out_dir / "index.html").write_text(
        env.get_template("board.html.j2").render(b=board, created=_dt.datetime.now().strftime("%Y-%m-%d %H:%M"))
    )
    board["index"] = str(out_dir / "index.html")
    return board


def terminal(board: Dict) -> str:
    lines = ["take board: %s  (best first)" % board["folder"], ""]
    for i, r in enumerate(board["takes"], 1):
        acc = r["coach"].get("accuracy")
        lines.append(
            "  %d. %-28s %-5s reds %d  ambers %d%s"
            % (
                i,
                r["take"],
                r["overall"].upper(),
                r["reds"],
                r["ambers"],
                "  lines %d%%" % round(acc * 100) if acc is not None else "",
            )
        )
    return "\n".join(lines)
