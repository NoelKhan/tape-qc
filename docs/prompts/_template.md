# NN: <feature name>

## Context

Read these first:

- `README.md` (Checks and presets, Honest limits) and `ROADMAP.md`
- `src/tape_qc/<module>.py`: <why>
- `tests/test_clips.py` and `src/tape_qc/fixtures.py`: how defects are generated and asserted

<Two or three sentences on the current behaviour and why it falls short.>

## Goal

<What the user can do afterwards, in one paragraph. Include the exact CLI or function signature.>

## Constraints

- No network, no committed media; add a fixture kind to `fixtures.KINDS` if needed.
- New thresholds go in `checks.BASE` (and `PRESETS` if they differ) with `why` and `fix`.
- Write the failing tests first. Keep functions small (flake8 max complexity 12).
- <feature-specific constraints>

## Acceptance criteria

- [ ] `ci/run.sh --fast` passes, with new tests: <test names>
- [ ] `bin/tape-qc <clip>` shows <expected result>
- [ ] README (checks table or flags) and ROADMAP updated

## Out of scope

- <things a reasonable person might add but shouldn't, in this PR>

## Done means

<One sentence: the observable result, merged, with the roadmap item moved to Now.>
