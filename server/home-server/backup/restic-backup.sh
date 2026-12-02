#!/usr/bin/env bash
# Backup dos perfis dos navegadores com restic. Roda como user unit (restic-backup.service).
# Pula (exit 0, sem parar nada) quando o destino esta inacessivel.
set -euo pipefail

ENV_FILE="${HOME_SERVER_ENV:-$HOME/.config/restic/home-server.env}"
EXCLUDES="${RESTIC_EXCLUDES:-$HOME/.config/restic/restic-excludes.txt}"
PROBE_TIMEOUT="${PROBE_TIMEOUT:-20}"
STAGGER_SECONDS="${STAGGER_SECONDS:-60}"

log() { printf '%s restic-backup: %s\n' "$(date -Is)" "$*"; }

if [ -z "${RESTIC_REPOSITORY:-}" ] && [ -r "$ENV_FILE" ]; then
  set -a
  # shellcheck disable=SC1090
  . "$ENV_FILE"
  set +a
fi

# Antes de parar qualquer navegador: o destino (desktop) responde?
if ! timeout "$PROBE_TIMEOUT" restic cat config >/dev/null 2>&1; then
  log "destino inacessivel; backup pulado (navegadores intactos)"
  exit 0
fi

stopped=()

restart_stopped() {
  local svc
  for svc in "${stopped[@]}"; do
    systemctl --user start "$svc" || log "falha ao religar $svc"
  done
  stopped=()
}
trap restart_stopped EXIT

for svc in chrome-cdp brave-cdp; do
  if systemctl --user is-active --quiet "$svc"; then
    systemctl --user stop "$svc"
    stopped+=("$svc")
  fi
done

paths=()
for p in "$HOME/chrome-profile" "$HOME/brave-profile" "$HOME/.config" "$HOME/.ssh/authorized_keys"; do
  if [ -e "$p" ]; then paths+=("$p"); fi
done

log "backup de ${#paths[@]} caminho(s)"
restic backup --exclude-file="$EXCLUDES" "${paths[@]}"

# Religa Chrome, espera, religa Brave (so os que estavam ativos).
remaining=()
for svc in "${stopped[@]}"; do
  if [ "$svc" = chrome-cdp ]; then
    systemctl --user start chrome-cdp
  else
    remaining+=("$svc")
  fi
done
stopped=("${remaining[@]}")
if [ "${#stopped[@]}" -gt 0 ]; then
  sleep "$STAGGER_SECONDS"
  restart_stopped
fi

restic forget --keep-daily 7 --keep-weekly 4 --keep-monthly 6 --prune
log "backup concluido"
