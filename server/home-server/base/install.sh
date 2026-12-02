#!/usr/bin/env bash
# server/home-server/base/install.sh: base install and hardening for the home server.
# Usage: LAN_CIDR=192.168.1.0/24 install.sh [--dry-run] [--with-xfce]
# Idempotent. --dry-run prints the actions and changes nothing.
set -euo pipefail

DRY_RUN=0
WITH_XFCE=0
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --with-xfce) WITH_XFCE=1 ;;
    -h|--help) sed -n '2,4p' "$0"; exit 0 ;;
    *) echo "unknown option: $arg" >&2; exit 64 ;;
  esac
done

# Abort before touching anything (a wrong ufw rule would lock out SSH).
if [ -z "${LAN_CIDR:-}" ]; then
  echo "error: LAN_CIDR is not set (example: LAN_CIDR=192.168.1.0/24)" >&2
  exit 2
fi
if ! [[ "$LAN_CIDR" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}/[0-9]{1,2}$ ]]; then
  echo "error: LAN_CIDR is not a valid IPv4 CIDR: $LAN_CIDR" >&2
  exit 2
fi

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SUDO=""
if [ "$(id -u)" -ne 0 ]; then SUDO="sudo"; fi

run() {
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "[dry-run] $*"
  else
    echo "+ $*"
    "$@"
  fi
}

# install_file <source in server/home-server/base> <destination>
install_file() {
  local src="$HERE/$1" dst="$2"
  run $SUDO install -D -m 644 "$src" "$dst"
}

PACKAGES=(openssh-server ufw unattended-upgrades systemd-zram-generator earlyoom memtest86+ jq curl ca-certificates)
if [ "$WITH_XFCE" -eq 1 ]; then
  echo "== optional XFCE (no recommends), boot stays multi-user.target =="
fi

echo "== packages =="
run $SUDO apt-get update
run $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y "${PACKAGES[@]}"
if [ "$WITH_XFCE" -eq 1 ]; then
  run $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends xorg xfce4 xfce4-terminal
  run $SUDO systemctl set-default multi-user.target
fi

echo "== config files =="
install_file 20auto-upgrades /etc/apt/apt.conf.d/20auto-upgrades
install_file zram-generator.conf /etc/systemd/zram-generator.conf
install_file watchdog.conf /etc/systemd/system.conf.d/10-watchdog.conf
install_file sysctl-home-server.conf /etc/sysctl.d/90-home-server.conf
install_file earlyoom.default /etc/default/earlyoom

echo "== firewall (allow SSH only from $LAN_CIDR; no Tailscale) =="
# Rules first, enable last, so the allow rule exists before deny takes effect.
run $SUDO ufw default deny incoming
run $SUDO ufw default allow outgoing
run $SUDO ufw allow from "$LAN_CIDR" to any app OpenSSH
run $SUDO ufw --force enable

echo "== sshd: keys only (keep a second SSH session open) =="
install_file sshd-hardening.conf /etc/ssh/sshd_config.d/10-home-server.conf
if [ "$DRY_RUN" -eq 1 ]; then
  echo "[dry-run] $SUDO sshd -t && systemctl reload ssh"
else
  # Roll back the drop-in if the config does not validate.
  if ! $SUDO sshd -t; then
    $SUDO rm -f /etc/ssh/sshd_config.d/10-home-server.conf
    echo "error: sshd config invalid; drop-in removed" >&2
    exit 1
  fi
  run $SUDO systemctl reload ssh
fi

echo "== apply =="
run $SUDO systemctl daemon-reload
run $SUDO systemctl restart systemd-zram-setup@zram0.service
run $SUDO sysctl --system
run $SUDO systemctl enable earlyoom
run $SUDO systemctl restart earlyoom
run $SUDO systemctl enable unattended-upgrades

echo "done"
