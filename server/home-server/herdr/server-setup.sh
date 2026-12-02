#!/usr/bin/env bash
# Passo 2 do R2, no servidor: verifica o hc no PATH e habilita o linger.
# Nunca instala o hc (isso é o passo 1, no desktop: hc machine add --install homeserver).
set -euo pipefail

if ! command -v hc >/dev/null 2>&1; then
  echo "erro: 'hc' não está no PATH deste servidor." >&2
  echo "Rode no desktop: hc machine add --install homeserver (passo 1 do R2)," >&2
  echo "e confira o PATH (ex.: ~/.local/bin) antes de repetir este script." >&2
  exit 1
fi

echo "hc encontrado: $(command -v hc)"
hc -V

user="${USER:-$(id -un)}"
echo "habilitando linger para $user (para o core sobreviver ao logout)"
sudo loginctl enable-linger "$user"

linger="$(loginctl show-user "$user" -p Linger --value 2>/dev/null || true)"
if [ "$linger" != "yes" ]; then
  echo "erro: linger não ficou ativo para $user (Linger=${linger:-desconhecido})." >&2
  exit 1
fi
echo "linger ativo para $user"
