# Roadmap

## Now (v1)

- Red/amber/green report (terminal, JSON, Jinja HTML) on loudness, true peak, clipping, noise
  floor, hum, black and white clipping, face headroom and centring, dead air, duration, size.
- Named presets (`naturalistic`, `bright`) with every band and reason visible; brief overrides.
- `--package`: slate card, dead-air trim, two-pass loudnorm, brief naming, size-capped two-pass
  x264 encode.
- home-studio-app library topics per check; selftape-coach report import (`--coach`).
- Deterministic generated fixtures, local CI and a GitHub workflow.
- Batch mode (take board): `tape-qc takes/` ranks a folder of takes on one `index.html`, with
  selftape-coach columns from `--coach-dir`; `--package` packages the best (was Next item 5;
  built for tape-day).

## Next

Each item has a ready-to-paste brief in [docs/prompts/](docs/prompts/).

1. Face exposure: measure luma and clipping on the face box, so a dark set and a dark face are
   told apart ([01](docs/prompts/01-face-exposure.md)).
2. Optional YuNet DNN face detector for profiles and low light ([02](docs/prompts/02-yunet-detector.md)).
3. Shot size and eyeline against the brief (close-up, mid shot) ([03](docs/prompts/03-shot-size.md)).
4. Reader balance: flag an off-camera reader louder than the actor ([04](docs/prompts/04-reader-balance.md)).
5. ~~Batch mode~~: done, see Now ([05](docs/prompts/05-batch-mode.md)).
6. Per-platform presets: read the upload specs that tapecheck researched (Actors Access, Casting
   Networks, Spotlight, WeAudition: size cap, formats, recommended height, naming, each with
   sources and a "last verified" date) from `tapecheck/presets/platforms.yaml`, with a
   `--platform` flag that sets `max_size_mb`, `naming` and the format check. The research is
   done; only the loader and flag are left. The public copy needs a vendored copy of the file.

## Later

- Run selftape-coach directly (`--coach-run`) instead of reading its JSON.
- Colour cast and white balance on the face.
