"""tape-qc command line."""

from __future__ import annotations

import argparse
import datetime as _dt
import os
import sys
from pathlib import Path
from typing import List, Optional

from . import brief as brief_mod
from . import checks, report
from .analyze import analyze
from .media import MediaError


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tape-qc", description="Technical preflight for self-tapes.")
    p.add_argument(
        "tape", type=Path, nargs="?", help="the take (mov, mp4, mkv ...), or a folder of takes for the take board"
    )
    p.add_argument("--brief", type=Path, help="brief YAML: limits, naming, size cap, slate, preset")
    p.add_argument("--preset", choices=sorted(checks.PRESETS), help="threshold preset (overrides the brief)")
    p.add_argument(
        "--package", action="store_true", help="also build the submission file: slate, trim, loudnorm, rename, size cap"
    )
    p.add_argument("--coach", type=Path, help="selftape-coach report.json to include in the HTML report")
    p.add_argument(
        "--coach-dir", type=Path, help="batch: selftape-coach reports as <dir>/<take>.json or <dir>/<take>/report.json"
    )
    p.add_argument("--out", type=Path, help="report folder (default .data/reports/<tape>-<time>)")
    p.add_argument(
        "--studio-url",
        default=os.environ.get("TAPE_QC_STUDIO_URL", ""),
        help="home-studio-app base URL for advice links, e.g. http://localhost:3000",
    )
    p.add_argument("--no-color", action="store_true")
    p.add_argument("--list-presets", action="store_true", help="print the presets and every threshold, then exit")
    return p


def list_presets() -> str:
    out = []
    for name, pre in checks.PRESETS.items():
        out.append("%s: %s" % (name, pre["about"]))
        for cid, d in checks.preset(name).items():
            out.append("  %-12s %s" % (cid, checks._band_text(d)))
        out.append("")
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    a = parser().parse_args(argv)
    if a.list_presets:
        print(list_presets())
        return 0
    if not a.tape:
        parser().error("give a tape to check")
    if not a.tape.exists():
        print("tape-qc: no such file: %s" % a.tape, file=sys.stderr)
        return 2
    if a.tape.is_dir():
        return main_batch(a)
    try:
        b = brief_mod.load(a.brief)
        res = analyze(a.tape, b, a.preset)
        coach = report.load_coach(a.coach)
        out = a.out or Path(".data/reports") / ("%s-%s" % (a.tape.stem, _dt.datetime.now().strftime("%Y%m%d-%H%M%S")))
        pkg = None
        if a.package:
            from .package import package

            pkg = package(a.tape, b, out)
        paths = report.write(out, res, a.studio_url, coach, pkg)
    except (MediaError, ValueError) as e:
        print("tape-qc: %s" % e, file=sys.stderr)
        return 2
    print(report.terminal(res, color=not a.no_color and sys.stdout.isatty()))
    if pkg:
        print(
            "\npackaged: %s  (%.1f MB, %.1f LUFS, %.1f dBTP)"
            % (pkg["output"], pkg["size_mb"], pkg["output_lufs"], pkg["output_true_peak"])
        )
        if pkg["under_cap"] is False:
            print(
                "warning: %.1f MB is over the %g MB cap even at the lowest bitrate; shorten the take"
                % (pkg["size_mb"], pkg["cap_mb"])
            )
    print("\nreport: %s" % paths["html"])
    return {"green": 0, "amber": 0, "red": 1}[res.overall]


def main_batch(a) -> int:
    """A folder: check every take, rank them on index.html, package only the best."""
    from . import batch

    try:
        b = brief_mod.load(a.brief)
        out = a.out or Path(".data/reports") / ("%s-%s" % (a.tape.name, _dt.datetime.now().strftime("%Y%m%d-%H%M%S")))
        board = batch.run(a.tape, b, out, a.preset, a.studio_url, a.coach_dir, a.package)
    except (MediaError, ValueError) as e:
        print("tape-qc: %s" % e, file=sys.stderr)
        return 2
    print(batch.terminal(board))
    if board.get("package"):
        print("\npackaged best take: %s" % board["package"]["output"])
    print("\ntake board: %s" % board["index"])
    return 1 if board["all_red"] else 0


if __name__ == "__main__":
    sys.exit(main())
