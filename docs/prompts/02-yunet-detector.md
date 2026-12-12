# 02: Optional YuNet face detector

## Context

Read these first:

- `README.md` (Honest limits: Haar misses profiles and low light)
- `src/tape_qc/video.py`: `_detector()` and `framing()`
- `tests/test_clips.py`

The Haar cascade is bundled with opencv-python-headless 4.x and needs no download, but it
misses profiles and faces in shadow.

## Goal

`--detector {haar,yunet}` (default `haar`). `yunet` uses `cv2.FaceDetectorYN` with the model
path from `--yunet-model PATH` or `$TAPE_QC_YUNET`; tape-qc never downloads it. `framing()`
takes a detector object with `detect(rgb_frame) -> list[(x, y, w, h)]`.

## Constraints

- No network in tests: unit-test the detector interface with a fake; a live YuNet test skips
  when the model file is absent.
- A missing model gives a clear error naming the file and where to get it.
- Keep the Haar path unchanged and the default.

## Acceptance criteria

- [ ] `ci/run.sh --fast` passes, with `test_framing_uses_detector_interface`
- [ ] `bin/tape-qc clip.mov --detector yunet` without a model exits 2 with a helpful message
- [ ] README flags table, Honest limits and ROADMAP updated

## Out of scope

- Landmarks, eyeline, MediaPipe.

## Done means

Users with the YuNet model get better detection; everyone else sees no change. Item 2 in Now.
