# Roadmap

## v1 (done)

- Red/amber/green report (terminal, JSON, Jinja HTML) on loudness, true peak, clipping, noise
  floor, hum, black and white clipping, face headroom and centring, dead air, duration, size.
- Named presets (`naturalistic`, `bright`) with every band and reason visible; brief overrides.
- `--package`: slate card, dead-air trim, two-pass loudnorm, brief naming, size-capped two-pass
  x264 encode.
- home-studio-app library topics per check; selftape-coach report import.
- Deterministic generated fixtures, local CI and a GitHub workflow.

## v2 ideas

- Exposure on the face region (face luma and contrast ratio) rather than the whole frame, so a
  dark set and a dark face are told apart.
- A DNN face model (OpenCV YuNet) as an option for profiles and low light.
- Eyeline and shot size against the brief (close-up vs mid shot).
- Reader-level check: the off-camera reader louder than the actor.
- Per-platform presets for upload limits and codecs.
- Run selftape-coach directly (`--coach-run`) instead of reading its JSON.
- Batch mode for a folder of takes with a comparison table.
