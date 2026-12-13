# tape-qc

A technical preflight for self-tapes. Point it at a take and a casting brief, and it tells you,
red/amber/green, whether the file is ready to send: loudness, true peak, audio clipping, noise
floor, mains hum, crushed blacks, blown highlights, face framing (headroom and centring),
dead air and duration against the brief. `--package` then builds the file you actually upload:
a slate card, dead air trimmed, loudness normalised, renamed to the brief's convention and
re-encoded under the size cap.

No terminal? [tapecheck](https://noelkhan.github.io/tapecheck/) runs the main sound, length and
size checks in your browser, with nothing uploaded.

It checks the technical side only. For the performance itself, run
[selftape-coach](https://github.com/NoelKhan/selftape-coach) and pass its report in with `--coach`; for fixing the room,
light and sound, each failing check links to the matching topic in
[home-studio-app](https://github.com/NoelKhan/home-studio-app)'s library.

## Why

Self-tapes get skipped for reasons that have nothing to do with the acting: a quiet take the
reader has to strain for, a hum from a ring light on the same socket, a head cut off by a
phone's auto-crop, a 3-minute file for a 2-minute brief, a 400 MB upload. All of these are
measurable. Thresholds come as named presets with the reason printed next to every check, so
a deliberately low-key look gets an explained amber instead of a hidden fail.

## Quick start

Needs Python 3.10+ and ffmpeg/ffprobe on `PATH` (or `/usr/local/bin`).

```bash
make setup                                   # .venv with numpy, opencv-python-headless 4.x, jinja2, pyyaml
bin/tape-qc take.mov --brief examples/brief.yaml
bin/tape-qc take.mov --brief examples/brief.yaml --package
bin/tape-qc take.mov --coach ../selftape-coach/.data/reports/take-*/report.json --studio-url http://localhost:3000
bin/tape-qc takes/ --brief examples/brief.yaml --coach-dir coach/ --package   # take board: rank a folder
bin/tape-qc --list-presets                   # every threshold and why
```

Output: the checks in the terminal, and a report folder (default `.data/reports/<tape>-<time>`)
with `report.html` and `report.json`, plus the packaged `.mp4` when you ask for it. The exit
code is 1 when any check is red, so it can gate a script.

| flag               | default                          | what                                                                  |
| ------------------ | -------------------------------- | --------------------------------------------------------------------- |
| `--brief FILE`     | none                             | limits, naming, size cap, slate, preset, threshold tweaks             |
| `--preset NAME`    | the brief's, else `naturalistic` | `naturalistic` or `bright`                                            |
| `--package`        | off                              | slate, trim, two-pass loudnorm, rename, size-capped encode            |
| `--coach FILE`     | none                             | a selftape-coach `report.json` shown in the same page                 |
| `--coach-dir DIR`  | none                             | batch: coach reports as `DIR/<take>.json` or `DIR/<take>/report.json` |
| `--studio-url URL` | `$TAPE_QC_STUDIO_URL`            | makes the home-studio-app topics clickable links                      |
| `--out DIR`        | `.data/reports/<tape>-<time>`    | report folder                                                         |

See [examples/brief.yaml](examples/brief.yaml) for every brief key.

## Take board (batch mode)

Give a folder instead of a file and tape-qc checks every `.mov .mp4 .m4v .mkv .webm` in it,
writes one report folder per take and an `index.html` with one row per take and one column per
check, best first: fewest reds, then fewest ambers, then line accuracy when `--coach-dir` has a
selftape-coach report for the take (with pace, dropped lines and the coach's notes alongside).
`--package` packages only the top take. Exit code 1 only when every take has a red.
[tape-day](https://github.com/NoelKhan/tape-day) calls this for each audition.

## Checks and presets

| check            | measured by                                                                                             | naturalistic (green / amber) |
| ---------------- | ------------------------------------------------------------------------------------------------------- | ---------------------------- |
| Loudness         | ffmpeg `ebur128`, integrated LUFS                                                                       | -26..-14 / -32..-11          |
| True peak        | `ebur128` true peak                                                                                     | ≤ -1 / ≤ 0 dBTP              |
| Audio clipping   | runs of 2+ samples at ≥ -0.1 dBFS (float decode)                                                        | 0 / ≤ 3 events               |
| Noise floor      | 10th percentile of 50 ms RMS levels                                                                     | ≤ -55 / ≤ -45 dBFS           |
| Mains hum        | 50/60 Hz + 3 harmonics in the quietest half-seconds, counted only 10 dB above the neighbouring spectrum | ≤ -65 / ≤ -55 dBFS           |
| Crushed blacks   | % of pixels at luma ≤ 4/255, frames every 0.5 s                                                         | ≤ 15 / ≤ 35 %                |
| Blown highlights | % of pixels at luma ≥ 251/255                                                                           | ≤ 1 / ≤ 3 %                  |
| Face visible     | OpenCV Haar frontal-face detector                                                                       | ≥ 80 / ≥ 40 % of frames      |
| Headroom         | head top (face box − 0.3 box heights) to the frame edge                                                 | 2..15 / -8..25 % of height   |
| Centring         | face centre to frame centre                                                                             | ≤ 8 / ≤ 15 % of width        |
| Dead air         | `silencedetect` at -45 dB, head + tail                                                                  | ≤ 3 s / amber above          |
| Duration, size   | ffprobe vs the brief                                                                                    | over max is red              |

`bright` (comedy, commercials, high-key) warns on crushed blacks at 3 % and tolerates 2 % of
blown highlights. A brief can override any band under `thresholds:`.

## Packaging

1. Finds the first and last sound with `silencedetect` and keeps `pad_seconds` either side.
2. Measures the trimmed take with `loudnorm` (pass 1), then applies it with the measured
   values and `linear=true` (pass 2), so the result lands on the target (default -16 LUFS,
   -1.5 dBTP) without pumping.
3. Draws a slate card with OpenCV (many ffmpeg builds lack `drawtext`) and concatenates it,
   with silence, in front of the take.
4. Names the file from the brief (`{last}_{first}_{role}_{project}` by default).
5. With `max_size_mb`, runs a two-pass libx264 encode at the bitrate that fits, re-encoding once
   at 85 % if it still lands over. Without a cap it encodes once at CRF 20.

## Architecture

```
bin/tape-qc          runs the CLI from .venv without installing
src/tape_qc/
  media.py           ffprobe, ffmpeg runner, audio decode, frame sampling
  audio.py           ebur128, loudnorm pass 1, silencedetect, clipping, noise floor, hum
  video.py           exposure clipping and Haar-based framing
  checks.py          presets, bands, explanations, home-studio-app topic map
  brief.py           brief YAML, naming, slate text
  analyze.py         measurements -> rated checks
  report.py          terminal, JSON, Jinja HTML (templates/report.html.j2), coach import
  package.py         slate, trim, loudnorm, size-capped encode
  fixtures.py        deterministic defect clips for tests
ci/run.sh            preflight, static, unit, e2e, demo
```

Tests never use committed media. `tape_qc.fixtures` draws a face and synthesises speech-like
audio with fixed seeds, then ffmpeg muxes eleven short clips (good, quiet, clipped, hummy,
noisy, off-centre, no face, low-key, blown, too long, silent). Each test asserts that a defect
trips its own check and nothing else.

```bash
ci/run.sh            # full: adds a demo that packages a generated take
ci/run.sh --fast     # what GitHub Actions runs (apt installs ffmpeg)
```

## Honest limits

- Framing uses OpenCV's Haar frontal-face cascade. It misses profiles, strong shadow across the
  face and some skin tones in low light; that is why "face visible" is amber, not red, until it
  drops under 40 %. Headroom is estimated from the face box, not a head segmentation.
- OpenCV 5 no longer bundles the cascades, so the project pins `opencv-python-headless<5`.
- Noise floor and hum read the quietest parts of the take. A take with no pauses at all reports
  the speech level as the floor.
- Exposure looks at the whole frame. A crushed background in a low-key setup is fine; a face in
  shadow is not, and v1 cannot tell the two apart beyond the face-visible check.
- Loudness targets for casting sites are not published; -16 LUFS is a common web-speech target,
  change it in the brief.
- Thresholds are guidance from common practice, not a standard. The report says so.

## Contributing

Issues and pull requests are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md) and the
[code of conduct](CODE_OF_CONDUCT.md). [docs/prompts/](docs/prompts/) has ready-made briefs for
the roadmap items.

## Licence

MIT. See [LICENSE](LICENSE).
