#!/usr/bin/env bash
# Installs the power-saving pieces of the home server: powertop, cpu-power,
# the powertop auto-tune unit, the radio/audio module blacklist and the
# /etc/default/home-server-power template (created only when missing).
# Idempotent. --dry-run prints the actions and changes nothing.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
readonly DEFAULTS=/etc/default/home-server-power
readonly MODPROBE_DEST=/etc/modprobe.d/home-server-blacklist.conf

dry_run=0
case "${1:-}" in
  --dry-run) dry_run=1 ;;
  "") ;;
  *) echo "usage: $0 [--dry-run]" >&2; exit 2 ;;
esac

if [ "$dry_run" -eq 0 ] && [ "$(id -u)" -ne 0 ]; then
  echo "run as root (sudo), or use --dry-run" >&2
  exit 1
fi

# Runs a command, or only prints it under --dry-run.
run() {
  if [ "$dry_run" -eq 1 ]; then
    echo "[dry-run] $*"
  else
    "$@"
  fi
}

# Copies $1 to $2 with mode $3 when the content differs. Prints what it did.
# Sets changed=1 when it wrote a file.
changed=0
copy_if_changed() {
  local src=$1 dst=$2 mode=$3
  if [ -f "$dst" ] && cmp -s "$src" "$dst"; then
    echo "unchanged: $dst"
    return 0
  fi
  changed=1
  if [ "$dry_run" -eq 1 ]; then
    echo "[dry-run] install -m $mode $src $dst"
  else
    install -m "$mode" "$src" "$dst"
    echo "installed: $dst"
  fi
}

run apt-get install -y --no-install-recommends powertop

copy_if_changed "$here/cpu-power.sh" /usr/local/sbin/cpu-power.sh 0755
copy_if_changed "$here/cpu-power.service" /etc/systemd/system/cpu-power.service 0644
copy_if_changed "$here/powertop-autotune.service" /etc/systemd/system/powertop-autotune.service 0644
copy_if_changed "$here/blacklist-radios-audio.conf" "$MODPROBE_DEST" 0644

if [ -e "$DEFAULTS" ]; then
  echo "kept existing: $DEFAULTS"
elif [ "$dry_run" -eq 1 ]; then
  echo "[dry-run] create $DEFAULTS with POWERTOP_KEEP_USB=\"\""
else
  cat > "$DEFAULTS" <<'EOF'
# Power settings for home-server units.
# POWERTOP_KEEP_USB: space-separated vid:pid of USB devices (HID/UPS) whose
# autosuspend powertop must not enable, e.g. POWERTOP_KEEP_USB="051d:0002 0764:0501".
POWERTOP_KEEP_USB=""
EOF
  echo "created: $DEFAULTS"
fi

# The blacklist is baked into the initramfs, so rebuild it only when it changed.
if [ "$changed" -eq 1 ]; then
  run udevadm control --reload
  run update-initramfs -u
else
  echo "no file changed: skipping udev reload and initramfs rebuild"
fi

run systemctl daemon-reload
run systemctl enable --now cpu-power.service powertop-autotune.service
