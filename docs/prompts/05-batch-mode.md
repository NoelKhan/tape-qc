# 05: Batch mode

## Context

Read these first:

- `src/tape_qc/cli.py`: `main()`
- `src/tape_qc/report.py` and `templates/report.html.j2`

Actors often shoot several takes and want to know which is technically best.

## Goal

`tape-qc takes/ --brief brief.yaml` (a folder) checks every video file in it, writes one
report folder per take, and an `index.html` table with one row per take and one column per
check, sorted by fewest reds then ambers. `--package` packages only the best take.

## Constraints

- Reuse `analyze()` and the per-take report unchanged.
- File types: .mov .mp4 .m4v .mkv .webm; skip others.
- Exit code 1 only if every take has a red.

## Acceptance criteria

- [ ] `ci/run.sh --fast` passes, with `test_batch_folder`
- [ ] A folder with `good.mov` and `quiet.mov` ranks `good` first in `index.html`
- [ ] README and ROADMAP updated

## Out of scope

- Comparing performances (that is selftape-coach's job).

## Done means

One command ranks a folder of takes, merged, item 5 in Now.
