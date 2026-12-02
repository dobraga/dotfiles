#!/usr/bin/env bash
# Instala o backup restic (rodar no servidor, como o usuario normal).
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cfg="$HOME/.config/restic"
unit_dir="$HOME/.config/systemd/user"

sudo apt-get install -y restic

install -d -m 700 "$cfg"
install -m 644 "$here/restic-excludes.txt" "$cfg/restic-excludes.txt"

env_file="$cfg/home-server.env"
if [ ! -e "$env_file" ]; then
  (
    umask 077
    cat >"$env_file" <<ENVEOF
# Preencher antes do primeiro backup. Sem segredo neste arquivo: a senha fica em RESTIC_PASSWORD_FILE.
# O destino e o desktop (so alcancavel com ele ligado).
RESTIC_REPOSITORY=sftp:<usuario>@<desktop>:<caminho>
RESTIC_PASSWORD_FILE=$cfg/password
ENVEOF
  )
  chmod 600 "$env_file"
  echo "criado $env_file (modelo, preencher)"
fi

install -d -m 755 "$HOME/.local/bin"
install -m 755 "$here/restic-backup.sh" "$HOME/.local/bin/restic-backup.sh"

install -d -m 755 "$unit_dir"
install -m 644 "$here/restic-backup.service" "$here/restic-backup.timer" "$unit_dir/"

systemctl --user daemon-reload
systemctl --user enable --now restic-backup.timer

cat <<MSG
Proximos passos (nao feitos aqui):
 1. Criar a senha em $cfg/password (modo 600) e guarda-la tambem no gerenciador de senhas: ela nao entra no backup.
 2. Preencher RESTIC_REPOSITORY em $env_file com o desktop ligado.
 3. Rodar 'restic init' (com o env carregado) uma vez; depois um backup manual e restore-test.sh.
MSG
