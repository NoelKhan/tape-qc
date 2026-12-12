# Contributing to tape-qc

Thanks for your interest! tape-qc checks a self-tape's sound, picture and length before you
send it, and packages it for upload. Issues, ideas and pull requests are welcome.

## Getting started

You need Python 3.10+ and ffmpeg.

```bash
make setup      # .venv with the requirements
make test       # unit and clip tests (clips are generated, nothing to download)
make ci         # ci/run.sh, the full local pipeline
```

## Changing thresholds

Every band lives in `src/tape_qc/checks.py` with a `why` and a `fix`. If you change one, say in
the PR what real takes it helps, and keep the clip tests passing: each fixture should trip only
its own check.

## Where changes land

This project is developed inside a larger private monorepo and published as a copy. Pull
requests here are reviewed and applied upstream, then synced back, so the commit that lands may
look different from yours. You are credited as co-author.
