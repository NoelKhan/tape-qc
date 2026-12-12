# 01: Face exposure

## Context

Read these first:

- `README.md` (Honest limits: exposure looks at the whole frame) and `ROADMAP.md`
- `src/tape_qc/video.py`: `exposure()` and `framing()`; the median face box is in `Framing.box`
- `src/tape_qc/checks.py`: `BASE`, `PRESETS`, `rate()`
- `tests/test_clips.py` and `src/tape_qc/fixtures.py`

Crushed blacks and blown highlights are measured over the whole frame, so a low-key set with a
well-lit face warns the same as a face in shadow.

## Goal

Add `face_luma` (mean luma of the face box, 0-255) and `face_clip` (% of face pixels at ≤ 4 or
≥ 251) checks, computed in `video.face_exposure(frames, box) -> FaceExposure`. They skip when
no face was found. In `naturalistic`, the whole-frame black-clip check stays as is; the face
checks carry the real judgement.

## Constraints

- No network, no committed media. Add fixture kinds `darkface` (face drawn at about 25% of its
  normal brightness) and `hotface` (face near white).
- New bands go in `checks.BASE` with `why` and `fix`; `bright` may be stricter on `face_luma`.
- Write the failing tests first. Keep functions small (flake8 max complexity 12).

## Acceptance criteria

- [ ] `ci/run.sh --fast` passes, with `test_defect_trips_only_its_checks[darkface]` and `[hotface]`
- [ ] `lowkey` stays amber on black_clip only, with face checks green
- [ ] README checks table and ROADMAP updated

## Out of scope

- Colour or white balance; skin-tone-specific targets.

## Done means

A dark face fails while a dark set with a lit face passes, merged, item 1 moved to Now.
