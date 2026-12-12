"""End to end on generated defect clips: each defect trips its own check and nothing else."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from tape_qc import audio, cli, media
from tape_qc.analyze import analyze
from tape_qc.brief import Brief

ROOT = Path(__file__).resolve().parents[1]

EXPECT = {
    "good": {},
    "quiet": {"loudness": "red"},
    "clipped": {"clipping": "red", "true_peak": "red", "loudness": "red"},
    "hummy": {"hum": "red", "noise_floor": "red"},
    "noisy": {"noise_floor": "red"},
    "offcentre": {"centring": "red"},
    "noface": {"face_found": "red", "headroom": "skip", "centring": "skip"},
    "lowkey": {"black_clip": "amber"},
    "blown": {"white_clip": "red"},
    "long": {"duration": "red"},
    "silent": {"loudness": "red"},
}
IGNORE = {"size", "dead_air"}


@pytest.fixture(scope="module")
def results(clips):
    b = Brief(max_seconds=10)
    return {k: analyze(p, b) for k, p in clips.items()}


@pytest.mark.parametrize("kind", sorted(EXPECT))
def test_defect_trips_only_its_checks(results, kind):
    got = {c.id: c.status for c in results[kind].checks if c.id not in IGNORE}
    want = {cid: "green" for cid in got}
    want.update(EXPECT[kind])
    assert got == want


def test_good_measures(results):
    m = results["good"].measurements
    assert -23 < m["integrated_lufs"] < -20
    assert m["mains_hz"] is None and m["clip_events"] == 0
    assert abs(m["offset_pct"]) < 3 and 2 < m["headroom_pct"] < 15
    assert m["first_sound"] == pytest.approx(1.0, abs=0.3)


def test_hum_mains_frequency(results):
    assert results["hummy"].measurements["mains_hz"] == 50


def test_bright_preset_is_stricter_on_blacks(clips):
    r = analyze(clips["lowkey"], Brief(), preset="bright")
    assert {c.id: c.status for c in r.checks}["black_clip"] == "red"


def test_cli_report_and_exit_code(clips, tmp_path, capsys):
    rc = cli.main(
        [
            str(clips["offcentre"]),
            "--out",
            str(tmp_path),
            "--no-color",
            "--coach",
            str(ROOT / "examples" / "coach-report.json"),
            "--studio-url",
            "http://localhost:3000",
        ]
    )
    assert rc == 1
    assert "FAIL  Centring" in capsys.readouterr().out
    data = json.loads((tmp_path / "report.json").read_text())  # strict JSON, no -Infinity
    assert data["overall"] == "red" and data["coach"]["notes"]
    page = (tmp_path / "report.html").read_text()
    assert 'href="http://localhost:3000/learn/video-composition"' in page
    assert "selftape-coach" in page and "Fix before sending" in page


def test_package(clips, tmp_path):
    brief = tmp_path / "brief.yaml"
    brief.write_text((ROOT / "examples" / "brief.yaml").read_text().replace("max_size_mb: 50", "max_size_mb: 0.5"))
    rc = cli.main(
        [str(clips["quiet"]), "--brief", str(brief), "--package", "--out", str(tmp_path / "out"), "--no-color"]
    )
    assert rc == 1  # the original is still too quiet
    pkg = json.loads((tmp_path / "out" / "report.json").read_text())["package"]
    out = Path(pkg["output"])
    assert out.name == "Rivera_Alex_Sam_Northern_Line.mp4"
    assert pkg["under_cap"] and out.stat().st_size <= 0.5e6
    assert pkg["output_lufs"] == pytest.approx(-16.0, abs=1.0)
    assert pkg["output_true_peak"] <= -1.0
    pr = media.probe(out)
    first, last = audio.speech_bounds(clips["quiet"], media.probe(clips["quiet"]).duration)
    assert pr.duration == pytest.approx(3 + (last - first) + 0.8, abs=0.3)  # slate + speech + pads
    first, _ = audio.speech_bounds(out, pr.duration)
    assert 2.9 <= first <= 3.6  # the slate is silent; sound starts with the take (pad noise is lifted too)


def test_bin_wrapper_lists_presets():
    p = subprocess.run(
        [str(ROOT / "bin" / "tape-qc"), "--list-presets"],
        capture_output=True,
        text=True,
        env={"TAPE_QC_PYTHON": sys.executable, "PATH": "/usr/bin:/bin"},
    )
    assert p.returncode == 0 and "naturalistic" in p.stdout and "bright" in p.stdout
