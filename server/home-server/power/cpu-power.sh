#!/usr/bin/env bash
# Sets the CPU governor to powersave and the energy preference to balance_power.
# Only amd-pstate drivers are touched; any other driver is refused.
#
# Usage: cpu-power.sh [--dry-run]
#   --dry-run  print the detected driver and the writes that would happen.
#              Needs no root and writes nothing.
set -euo pipefail
shopt -s nullglob

readonly CPUFREQ_ROOT="${CPUFREQ_ROOT:-/sys/devices/system/cpu/cpufreq}"
readonly WANT_GOVERNOR=powersave
readonly WANT_EPP=balance_power

dry_run=0
case "${1:-}" in
  --dry-run) dry_run=1 ;;
  "") ;;
  *) echo "usage: $0 [--dry-run]" >&2; exit 2 ;;
esac

log() { echo "cpu-power: $*"; }
die() { echo "cpu-power: $*" >&2; exit 1; }

policies=("$CPUFREQ_ROOT"/policy*)
[ "${#policies[@]}" -gt 0 ] || die "no cpufreq policies under $CPUFREQ_ROOT"

driver=$(cat "${policies[0]}/scaling_driver")
log "detected driver: $driver"

case "$driver" in
  amd-pstate|amd-pstate-epp) ;;
  *)
    if [ "$dry_run" -eq 1 ]; then
      log "would write nothing: driver '$driver' is not amd-pstate or amd-pstate-epp"
      exit 0
    fi
    die "refusing to write: driver '$driver' is not amd-pstate or amd-pstate-epp"
    ;;
esac

if [ "$dry_run" -eq 0 ] && [ "$(id -u)" -ne 0 ]; then
  die "must run as root (writes to sysfs); use --dry-run to preview"
fi

# Writes $2 to $1 only when the current value differs (idempotent).
write_if_differs() {
  local file=$1 value=$2 current
  current=$(cat "$file")
  if [ "$current" = "$value" ]; then
    log "unchanged: $file = $value"
    return 0
  fi
  if [ "$dry_run" -eq 1 ]; then
    log "would write $value to $file (currently $current)"
    return 0
  fi
  printf '%s\n' "$value" > "$file"
  log "wrote $value to $file"
}

for pol in "${policies[@]}"; do
  case " $(cat "$pol/scaling_available_governors") " in
    *" $WANT_GOVERNOR "*) ;;
    *) die "$pol does not offer the $WANT_GOVERNOR governor" ;;
  esac
  write_if_differs "$pol/scaling_governor" "$WANT_GOVERNOR"

  epp_file="$pol/energy_performance_preference"
  if [ -f "$epp_file" ]; then
    case " $(cat "$pol/energy_performance_available_preferences") " in
      *" $WANT_EPP "*) ;;
      *) die "$pol does not offer the $WANT_EPP preference" ;;
    esac
    write_if_differs "$epp_file" "$WANT_EPP"
  else
    log "no energy_performance_preference in $pol (passive mode); skipping EPP"
  fi
done
