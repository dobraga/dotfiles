#!/usr/bin/env bash
# Samples CPU package power at idle with turbostat and asks for the wall-socket
# reading over the same window, so both numbers can be recorded together.
#
# Usage: sudo measure-idle.sh [seconds]   (default 300, multiple of 30; needs root for turbostat)
set -euo pipefail

seconds=${1:-300}
interval=30

[[ "$seconds" =~ ^[0-9]+$ ]] && [ "$seconds" -ge "$interval" ] \
  || { echo "usage: $0 [seconds >= $interval]" >&2; exit 2; }
command -v turbostat >/dev/null \
  || { echo "turbostat not found: install the linux-tools package for the running kernel" >&2; exit 1; }
[ "$(id -u)" -eq 0 ] || { echo "run as root: turbostat reads MSRs" >&2; exit 1; }

samples=$(( seconds / interval ))
echo "Sampling PkgWatt for ${seconds}s ($samples x ${interval}s). Keep the server idle."

out=$(turbostat --quiet --show PkgWatt --interval "$interval" --num_iterations "$samples")

avg=$(printf '%s\n' "$out" | awk '$1 ~ /^[0-9]+(\.[0-9]+)?$/ { s += $1; n++ } END { if (n) printf "%.2f", s / n; else exit 1 }') \
  || { echo "no PkgWatt samples parsed from turbostat" >&2; exit 1; }

echo "CPU package average: ${avg} W over ${seconds}s"

if [ -t 0 ]; then
  read -r -p "Wall-socket meter average over the same window (W): " wall
  echo "Record in README 'As built': package=${avg} W, wall=${wall} W, window=${seconds}s"
else
  echo "Read the wall-socket meter over the same window and record both values in README 'As built'."
fi
