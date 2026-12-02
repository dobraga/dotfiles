#!/usr/bin/env bash
# Checa a exposição do servidor doméstico: listeners das portas CDP, perfis
# dos navegadores, ufw e sshd. Sai 0 sem falhas; sai 1 se alguma checagem falhar.
#
# Uso: check-exposure.sh [--ports-only]
#   --ports-only  só checa as portas (sem perfis, ufw nem sshd; sem sudo)
#   PORTS="9222 9223"  portas CDP a checar (padrão 9222 9223)
set -euo pipefail

ports_only=0
case "${1:-}" in
  --ports-only) ports_only=1 ;;
  "") ;;
  *)
    echo "uso: $0 [--ports-only]" >&2
    exit 2
    ;;
esac

fails=0
warns=0
fail() { echo "FAIL: $*"; fails=$((fails + 1)); }
warn() { echo "WARN: $*"; warns=$((warns + 1)); }
ok() { echo "ok:   $*"; }

read -r -a ports <<<"${PORTS:-9222 9223}"

echo "== listeners TCP (ss -H -tlnp) =="
ss -H -tlnp || warn "ss indisponível; listeners não listados"

echo "== portas CDP: ${ports[*]} =="
for port in "${ports[@]}"; do
  if [[ ! "$port" =~ ^[0-9]+$ ]]; then
    fail "porta inválida: $port"
    continue
  fi
  lines=$(ss -H -tln "sport = :$port" || true)
  if [[ -z "$lines" ]]; then
    warn "porta $port não está escutando (suba o navegador antes de checar)"
    continue
  fi
  while IFS= read -r line; do
    local_addr=$(awk '{print $4}' <<<"$line")
    host=${local_addr%:*}
    host=${host#\[}
    host=${host%\]}
    case "$host" in
      127.0.0.1 | ::1) ok "porta $port escuta em $host" ;;
      *) fail "porta $port escuta em $host (deve ser 127.0.0.1 ou [::1])" ;;
    esac
  done <<<"$lines"
done

if (( ports_only == 0 )); then
  echo "== perfis dos navegadores =="
  for dir in "$HOME/chrome-profile" "$HOME/brave-profile"; do
    if [[ -d "$dir" ]]; then
      mode=$(stat -c '%a' "$dir")
      if [[ "$mode" == 700 ]]; then
        ok "$dir modo 700"
      else
        fail "$dir modo $mode (deve ser 700)"
      fi
    else
      warn "$dir não existe (ainda não foi usado)"
    fi
  done

  echo "== firewall e sshd (sudo -n) =="
  if sudo -n true 2>/dev/null; then
    ufw_out=$(sudo -n ufw status verbose 2>/dev/null || true)
    if grep -q '^Status: active' <<<"$ufw_out"; then
      ok "ufw ativo"
    else
      fail "ufw não está ativo (ou não foi possível ler o status)"
    fi
    if grep -q 'deny (incoming)' <<<"$ufw_out"; then
      ok "ufw com deny (incoming)"
    else
      fail "ufw sem deny (incoming)"
    fi

    sshd_out=$(sudo -n sshd -T 2>/dev/null || true)
    if grep -qx 'passwordauthentication no' <<<"$sshd_out"; then
      ok "sshd com passwordauthentication no"
    else
      fail "sshd sem passwordauthentication no (ou sshd -T não respondeu)"
    fi
  else
    warn "sudo -n indisponível: checagens de ufw e sshd puladas"
  fi
fi

echo "== resumo: $fails falha(s), $warns aviso(s) =="
if (( fails > 0 )); then
  exit 1
fi
exit 0
