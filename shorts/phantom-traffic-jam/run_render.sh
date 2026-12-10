#!/usr/bin/env bash
# Crash-proof render driver: runs render.py in short-lived processes until every frame
# exists. A crashed process (the software-GL renderer here segfaults now and then) only
# loses the frame in flight. Stops if 3 runs in a row make no progress.
#   ./run_render.sh preview            # or: animatic --step 6 / final --wide-samples 16
set -u
preset=$1; shift
PY=${PY:-/home/user/tools/blender-venv/bin/python}
cd "$(dirname "$0")"
mkdir -p "frames/$preset/raw"
log="${LOG:-frames/$preset/render.log}"
stall=0
while true; do
  before=$(ls "frames/$preset/raw" | wc -l)
  "$PY" render.py --preset "$preset" --max "${CHUNK:-60}" "$@" >> "$log" 2>&1
  code=$?
  after=$(ls "frames/$preset/raw" | wc -l)
  left=$(grep -E "^\[render\] process done" "$log" | tail -1 | sed -n 's/.*; \([0-9]*\) left/\1/p')
  echo "[driver] exit=$code frames $before -> $after" >> "$log"
  if [ "$code" = "0" ] && [ "${left:-1}" = "0" ]; then echo "[driver] all done" >> "$log"; break; fi
  if [ "$after" -le "$before" ]; then stall=$((stall + 1)); else stall=0; fi
  if [ "$stall" -ge 3 ]; then echo "[driver] no progress in 3 runs, stopping" >> "$log"; exit 1; fi
done
