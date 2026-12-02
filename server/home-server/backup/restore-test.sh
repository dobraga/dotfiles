#!/usr/bin/env bash
# Restaura o ultimo snapshot num diretorio temporario e confere o conteudo.
set -euo pipefail

ENV_FILE="${HOME_SERVER_ENV:-$HOME/.config/restic/home-server.env}"

if [ -z "${RESTIC_REPOSITORY:-}" ] && [ -r "$ENV_FILE" ]; then
  set -a
  # shellcheck disable=SC1090
  . "$ENV_FILE"
  set +a
fi

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

restic restore latest --target "$tmp"

fail=0
for prof in chrome-profile brave-profile; do
  d="$tmp$HOME/$prof"
  if [ -f "$d/Default/Network/Cookies" ] || [ -f "$d/Default/Cookies" ]; then
    echo "ok: cookies em $prof"
  else
    echo "FALHA: sem Default/Network/Cookies nem Default/Cookies em $prof" >&2
    fail=1
  fi
done

if [ -d "$tmp$HOME/.config" ] && [ -n "$(find "$tmp$HOME/.config" -type f -print -quit)" ]; then
  echo "ok: arquivo de config restaurado"
else
  echo "FALHA: nenhum arquivo em .config" >&2
  fail=1
fi

restic check || fail=1

exit "$fail"
