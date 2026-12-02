#!/usr/bin/env bash
# No desktop: valida a conexão com o herdr-core do servidor (passo 2 do R2).
# Não repete o passo 1 (hc machine add --install homeserver); só checa
# `hc exec --on homeserver hc server status` e exige keeps_running_after_logout:true.
# Uso: desktop-connect.sh [--dry-run] [MAQUINA]   (padrão: homeserver)
set -euo pipefail

dry_run=0
machine="homeserver"
for arg in "$@"; do
  case "$arg" in
    --dry-run) dry_run=1 ;;
    -h | --help)
      echo "uso: $0 [--dry-run] [MAQUINA]"
      exit 0
      ;;
    -*)
      echo "erro: opção desconhecida: $arg" >&2
      exit 2
      ;;
    *) machine="$arg" ;;
  esac
done

if ! command -v hc >/dev/null 2>&1; then
  echo "erro: 'hc' não está no PATH; instale o herdr-core no desktop primeiro." >&2
  exit 2
fi

if [ "$dry_run" -eq 1 ]; then
  echo "[dry-run] hc machine ls"
  echo "[dry-run] hc exec --on $machine --timeout 120 -- hc server status"
  echo "[dry-run] hc -V"
  echo "[dry-run] (se as versões diferirem) hc machine update $machine"
  exit 0
fi

echo "+ hc exec --on $machine --timeout 120 -- hc server status"
status="$(hc exec --on "$machine" --timeout 120 -- hc server status)" || {
  echo "erro: não consegui rodar 'hc server status' em $machine." >&2
  echo "Confira 'hc machine ls' e se o passo 1 (hc machine add --install $machine) foi feito." >&2
  exit 1
}
echo "$status"

if ! printf '%s' "$status" | tr -d ' \n' | grep -q '"keeps_running_after_logout":true'; then
  echo "erro: keeps_running_after_logout não é true em $machine." >&2
  echo "Rode herdr/server-setup.sh no servidor (habilita o linger)." >&2
  exit 1
fi
echo "ok: keeps_running_after_logout:true"

remote_ver="$(printf '%s' "$status" | tr -d ' \n' | sed -n 's/.*"version":"\([^"]*\)".*/\1/p')"
local_ver="$(hc -V | awk '{print $NF}')"
if [ -n "$remote_ver" ] && [ "$remote_ver" != "$local_ver" ]; then
  echo "aviso: versões diferentes (desktop $local_ver, servidor $remote_ver)." >&2
  echo "sugestão: hc machine update $machine" >&2
fi
