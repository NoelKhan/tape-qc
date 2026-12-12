# 03: Shot size and eyeline

## Context

Read these first:

- `src/tape_qc/video.py`: `Framing.face_height_pct` and `headroom_pct`
- `src/tape_qc/brief.py`: brief keys
- `src/tape_qc/checks.py`

Face height is measured but not rated, and briefs often ask for a specific framing.

## Goal

Brief key `framing: close-up | mid | wide` (optional). A `shot_size` check rates
`face_height_pct` against bands per framing (close-up ≈ 35-60%, mid ≈ 18-35%, wide < 18%) and
an `eyeline` check rates the eye line (face box top + 0.4 × height) against the upper third.
Both skip with no face or no `framing` in the brief.

## Constraints

- Bands live in `checks.BASE` with `why` and `fix`; explain that these are conventions.
- Add fixture kinds `wide` (small face) and `tight` (large face).

## Acceptance criteria

- [ ] `ci/run.sh --fast` passes, with `test_shot_size_against_brief`
- [ ] `good` passes with `framing: close-up`, and `wide` is red with it
- [ ] examples/brief.yaml documents `framing`; README and ROADMAP updated

## Out of scope

- Rule-of-thirds composition for two-handers.

## Done means

A tape shot wider than the brief asks for is flagged, merged, item 3 in Now.
