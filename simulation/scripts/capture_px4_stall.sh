#!/usr/bin/env bash
# #73: capture PX4 stall diagnostics before restarting the console stack.
#
#   bash simulation/scripts/capture_px4_stall.sh <run-dir>
#
# Writes battery_status, work_queue status, perf and every px4 thread's /proc stat into
# <run-dir>/stall-<UTC>/. Read-only: restarts and kills nothing; a failing probe is noted in
# its file and the rest still run. px4 binaries are found as in sitl_executor.sh
# ($ARGUS_DEPS or ~/argus-deps), falling back to PATH.
set -uo pipefail

RUN="${1:?usage: capture_px4_stall.sh <run-dir>}"
DEPS="${ARGUS_DEPS:-$HOME/argus-deps}"
export PATH="$DEPS/PX4-Autopilot/build/px4_sitl_default/bin:$PATH"
OUT="$RUN/stall-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$OUT" || exit 1

probe() { # probe <file> <command...>
  local file="$1"
  shift
  timeout 10 "$@" > "$OUT/$file" 2>&1 || echo "[capture] '$*' failed (exit $?)" >> "$OUT/$file"
}

probe battery_status.txt px4-listener battery_status
probe work_queue.txt px4-work_queue status
probe perf.txt px4-perf

PID="$(pgrep -xo px4 || true)"
if [[ -n "$PID" ]]; then
  for stat in /proc/"$PID"/task/*/stat; do cat "$stat" 2>/dev/null; done > "$OUT/proc-stat.txt"
else
  echo "[capture] no px4 process found" > "$OUT/proc-stat.txt"
fi
echo "[capture] wrote $OUT"
