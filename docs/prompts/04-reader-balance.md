# 04: Reader balance

## Context

Read these first:

- `src/tape_qc/audio.py`: `silences()`, `speech_bounds()`, `noise_floor()`
- `src/tape_qc/fixtures.py`: `speech()` and `soundtrack()`

A common self-tape fault is an off-camera reader standing nearer the mic than the actor, so
the cues are louder than the performance.

## Goal

`audio.voice_segments(x) -> list[(start, end, level_db, f0_hz)]` splits speech into phrases and
estimates pitch per phrase. A `reader_balance` check reports the level gap between the two
pitch clusters and is amber when the quieter one is the longer-speaking one by more than 6 dB.
It skips with a single voice.

## Constraints

- numpy only, no new dependency. Pitch by autocorrelation is enough.
- Add fixture kind `loudreader` (two synthetic voices, the second 9 dB louder and shorter).
- Explain in `why` that the check guesses who is who from speaking time.

## Acceptance criteria

- [ ] `ci/run.sh --fast` passes, with `test_reader_balance`
- [ ] `loudreader` is amber; `good` skips
- [ ] README checks table and ROADMAP updated

## Out of scope

- Speaker diarisation models; separating the voices.

## Done means

A tape where the reader drowns out the actor is flagged, merged, item 4 in Now.
