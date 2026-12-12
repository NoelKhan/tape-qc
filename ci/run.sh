#!/usr/bin/env bash
# shellcheck disable=SC2329  # stage_* functions are called indirectly
# tape-qc local CI. Usage: ci/run.sh [--fast]   (STAGES=a,b to pick stages)
#   full : preflight, static, unit, e2e, demo (e2e/demo skip when ffmpeg is missing)
#   fast : preflight, static, unit, e2e; no network, no models
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
ROOT=$PWD
FAST=0
for a in "$@"; do
  case "$a" in
    --fast) FAST=1 ;;
    -h|--help) sed -n 2,4p "$0"; exit 0 ;;
    *) echo "unknown option: $a" >&2; exit 64 ;;
  esac
done
if [ -n "${STAGES:-}" ]; then
  IFS=',' read -r -a RUN_STAGES <<<"$STAGES"
elif [ "$FAST" = 1 ]; then
  RUN_STAGES=(preflight static unit e2e)
else
  RUN_STAGES=(preflight static unit e2e demo)
fi

RUN_ID="$(date +%Y%m%d-%H%M%S)"
OUT="$ROOT/.data/ci/$RUN_ID"
mkdir -p "$OUT"
PY="${TAPE_QC_PYTHON:-$ROOT/.venv/bin/python}"
BASE_PY="${TAPE_QC_BASE_PYTHON:-}"
if [ -z "$BASE_PY" ]; then
  if [ -x /usr/local/bin/python3.13 ]; then BASE_PY=/usr/local/bin/python3.13; else BASE_PY=python3; fi
fi
export PYTHONPYCACHEPREFIX="$ROOT/.data/pycache"
export PIP_CACHE_DIR="$ROOT/.data/pip-cache"
export TAPE_QC_FIXTURES="$ROOT/.data/fixtures/$RUN_ID"
RESULTS=()
FAILED=0

have_ffmpeg() { command -v ffmpeg >/dev/null || [ -x /usr/local/bin/ffmpeg ]; }

stage_preflight() {
  if [ ! -x "$PY" ]; then
    echo "creating .venv from $BASE_PY"
    "$BASE_PY" -m venv "$ROOT/.venv" || return 1
    PY="$ROOT/.venv/bin/python"
  fi
  "$PY" -c 'import sys; assert sys.version_info >= (3, 10), sys.version; print(sys.version)' || return 1
  if ! "$PY" -c 'import cv2, numpy, jinja2, yaml, pytest, pyflakes' 2>/dev/null; then
    "$PY" -m pip install -q -r requirements.txt || return 1
  fi
  "$PY" -c 'import cv2; print("opencv", cv2.__version__)'
  if have_ffmpeg; then ffmpeg -hide_banner -version | head -1; else echo "ffmpeg missing: e2e and demo will skip"; fi
}

stage_static() {
  "$PY" -m compileall -q src tests || return 1
  "$PY" -m pyflakes src tests || return 1
  if command -v shellcheck >/dev/null; then shellcheck ci/*.sh bin/tape-qc; else echo "shellcheck not installed; skipped"; fi
}

stage_unit() {
  "$PY" -m pytest -q -p no:cacheprovider tests/test_units.py
}

stage_e2e() {
  if ! have_ffmpeg; then echo "SKIP: ffmpeg not installed"; return 0; fi
  "$PY" -m pytest -q -p no:cacheprovider tests/test_clips.py
}

stage_demo() {
  if ! have_ffmpeg; then echo "SKIP: ffmpeg not installed"; return 0; fi
  "$PY" -m tape_qc.fixtures "$TAPE_QC_FIXTURES" >/dev/null || return 1
  TAPE_QC_PYTHON="$PY" bin/tape-qc "$TAPE_QC_FIXTURES/good.mov" --brief examples/brief.yaml --package \
    --coach examples/coach-report.json --out "$OUT/demo" --no-color || return 1
  test -s "$OUT/demo/report.html" && test -s "$OUT/demo/Rivera_Alex_Sam_Northern_Line.mp4"
}

export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
for s in "${RUN_STAGES[@]}"; do
  if ! declare -F "stage_$s" >/dev/null; then echo "unknown stage: $s" >&2; exit 64; fi
  printf '== %s\n' "$s"
  start=$(date +%s)
  stage_"$s" >"$OUT/$s.log" 2>&1
  rc=$?
  dur=$(( $(date +%s) - start ))
  status=pass
  if [ $rc -eq 0 ] && grep -q '^SKIP:' "$OUT/$s.log"; then status=skip; fi
  if [ $rc -ne 0 ]; then status=fail; FAILED=1; fi
  tail -n 3 "$OUT/$s.log" | sed 's/^/   /'
  printf '   -> %s (%ss)\n' "$status" "$dur"
  RESULTS+=("$s|$status|$dur")
  [ $rc -ne 0 ] && break
done
rm -rf "$TAPE_QC_FIXTURES"

{
  echo "# tape-qc CI $RUN_ID"
  echo
  echo "| stage | result | seconds |"
  echo "|---|---|---|"
  for r in "${RESULTS[@]}"; do IFS='|' read -r n st d <<<"$r"; echo "| $n | $st | $d |"; done
} >"$OUT/report.md"
{
  printf '{"run":"%s","ok":%s,"stages":[' "$RUN_ID" "$([ $FAILED = 0 ] && echo true || echo false)"
  sep=""
  for r in "${RESULTS[@]}"; do IFS='|' read -r n st d <<<"$r"; printf '%s{"name":"%s","result":"%s","seconds":%s}' "$sep" "$n" "$st" "$d"; sep=","; done
  printf ']}\n'
} >"$OUT/report.json"
echo "report: $OUT/report.md"
exit $FAILED
