"""Pure-Python units: thresholds, presets, brief, signal maths. No ffmpeg needed."""

import json
from pathlib import Path

import numpy as np
import pytest

from tape_qc import audio, brief, checks, report

ROOT = Path(__file__).resolve().parents[1]


def test_bands_and_absolute():
    spec = checks.preset("naturalistic")
    assert checks.rate("loudness", -20.0, spec).status == "green"
    assert checks.rate("loudness", -29.0, spec).status == "amber"
    assert checks.rate("loudness", -40.0, spec).status == "red"
    assert checks.rate("centring", -12.0, spec).status == "amber"  # uses |offset|
    assert checks.rate("headroom", None, spec).status == "skip"


def test_presets_differ_on_purpose():
    nat, bright = checks.preset("naturalistic"), checks.preset("bright")
    assert checks.rate("black_clip", 25.0, nat).status == "amber"
    assert checks.rate("black_clip", 25.0, bright).status == "red"
    for name in checks.PRESETS:
        for d in checks.preset(name).values():
            assert d["why"] and d["fix"], "every check explains itself"


def test_brief_overrides_and_unknown():
    spec = checks.preset("naturalistic", {"black_clip": {"green": [None, 50]}})
    assert checks.rate("black_clip", 40.0, spec).status == "green"
    with pytest.raises(ValueError):
        checks.preset("naturalistic", {"nope": {}})
    with pytest.raises(ValueError):
        checks.preset("dark")


def test_duration_and_size():
    assert checks.duration_check(130, None, 120).status == "red"
    assert checks.duration_check(20, 30, 120).status == "amber"
    assert checks.duration_check(60, None, 120).status == "green"
    assert checks.duration_check(60, None, None).status == "skip"
    assert checks.size_check(60_000_000, 50).status == "amber"
    assert checks.overall([checks.duration_check(60, None, 120), checks.duration_check(130, None, 120)]) == "red"


def test_example_brief_and_naming():
    b = brief.load(ROOT / "examples" / "brief.yaml")
    assert b.filename() == "Rivera_Alex_Sam_Northern_Line.mp4"
    assert b.max_size_mb == 50 and b.slate()[0] == "Alex Rivera"
    b.naming = "{last} {role}/{take}?"
    assert b.filename(".mov") == "Rivera_Sam_1.mov"
    b.naming = "{agent}"
    with pytest.raises(ValueError):
        b.filename()


def test_clipping_counts_runs():
    x = np.zeros(1000)
    x[100:105] = 1.0
    x[500] = -1.0  # single sample: not an event
    events, frac = audio.clipping(x)
    assert events == 1 and frac == pytest.approx(6 / 1000)


def test_hum_and_noise_floor():
    rate = 48000
    rng = np.random.default_rng(0)
    t = np.arange(rate * 4) / rate
    room = rng.standard_normal(len(t)) * 10 ** (-70 / 20)
    level, f0 = audio.hum(room)
    assert f0 is None and level == float("-inf")
    hummy = room + 0.02 * np.sin(2 * np.pi * 60 * t)
    level, f0 = audio.hum(hummy)
    assert f0 == 60 and -40 < level < -34  # 0.02 peak sine = -37 dBFS RMS
    assert audio.noise_floor(room) == pytest.approx(-70, abs=1.5)


def test_coach_report_loads():
    c = report.load_coach(ROOT / "examples" / "coach-report.json")
    assert ("Accuracy", "94%") in c["tiles"] and c["notes"]


def test_advice_slugs_exist_in_home_studio_app():
    lib = ROOT.parent / "home-studio-app" / "src" / "content" / "library.json"
    if not lib.exists():
        pytest.skip("home-studio-app not alongside (standalone copy)")
    slugs = {t["slug"] for t in json.loads(lib.read_text())["topics"]}
    for topics in checks.ADVICE.values():
        for slug, _ in topics:
            assert slug in slugs, slug


def test_batch_rank_key_and_takes(tmp_path):
    from tape_qc import batch

    for n in ("b.MOV", "a.mp4", "c.txt", "d.webm"):
        (tmp_path / n).write_text("x")
    assert [p.name for p in batch.takes_in(tmp_path)] == ["a.mp4", "b.MOV", "d.webm"]
    rows = [
        {"take": "x", "reds": 0, "ambers": 1, "coach": {"accuracy": 0.99}},
        {"take": "y", "reds": 0, "ambers": 1, "coach": {"accuracy": 0.80}},
        {"take": "z", "reds": 0, "ambers": 0, "coach": {}},
        {"take": "w", "reds": 1, "ambers": 0, "coach": {"accuracy": 1.0}},
    ]
    assert [r["take"] for r in sorted(rows, key=batch.rank_key)] == ["z", "x", "y", "w"]
