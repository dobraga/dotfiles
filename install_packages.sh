#!/usr/bin/env bash
# Installs every package and tool. Run before install_dotfiles.sh, which only links config.
DOTFILES_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PATH="$HOME/.local/bin:$HOME/.bun/bin:$HOME/.cargo/bin:$PATH"
mkdir -p "$HOME/.local/bin"
HERDR_HOME="${HOME}/.config/herdr-app"
HERDR_CHAT_DIR="${HOME}/src/herdr-chat"
CM_BIN="${HOME}/.local/bin/claude-mem"

# Install font (skipped when already installed)
if ! compgen -G "$HOME/.fonts/FiraCodeNerdFont*" >/dev/null; then
  curl -OL https://github.com/ryanoasis/nerd-fonts/releases/download/v3.1.1/FiraCode.zip
  unzip FiraCode.zip -d ~/.fonts
  rm FiraCode.zip
  fc-cache -f -v
fi

# Install kitty terminal (config is linked by install_dotfiles.sh)
sudo apt install -y kitty

# Install Herdr (config is linked by install_dotfiles.sh)
curl -fsSL https://releases.herdr.dev/app/install.sh | sh

# Install herdr-tasks, the scheduler behind the Tasks panel. It lives in the herdr-mods repo (tools/herdr-tasks, TypeScript on bun):
# its install.sh links the CLI into ~/.local/bin and installs the login service (systemd user unit / launchd agent); skipped without bun.
install_herdr_tasks() {
  local mods_dir="$HOME/src/herdr-mods"
  if [ ! -d "$mods_dir/.git" ]; then
    mkdir -p "$(dirname "$mods_dir")"
    git clone https://github.com/dobraga/herdr-mods.git "$mods_dir" || { echo "herdr-tasks: could not clone herdr-mods, skipping" >&2; return 0; }
  fi
  "$mods_dir/install.sh" dg-tasks || echo "herdr-tasks: install failed, skipping" >&2
  return 0
}

# Install Rust (skipped when cargo is already installed)
if ! command -v cargo >/dev/null; then
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
  source $HOME/.cargo/env
fi
cargo install bat exa ytop ripgrep

# Install Docker
sudo apt install -y ca-certificates curl gnupg

sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg   
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

## Docker sem sudo
sudo usermod -aG docker ${USER}

# Install zsh
sudo apt install -y zsh
sh -c "$(curl -fsSL https://starship.rs/install.sh)" -- -y
RUNZSH=no KEEP_ZSHRC=yes CHSH=no sh -c "$(curl -fsSL https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/master/tools/install.sh)"
[ -d "${ZSH_CUSTOM:-$HOME/.oh-my-zsh/custom}/plugins/zsh-autosuggestions" ] || git clone https://github.com/zsh-users/zsh-autosuggestions "${ZSH_CUSTOM:-$HOME/.oh-my-zsh/custom}/plugins/zsh-autosuggestions" --depth=1
[ -d "${ZSH_CUSTOM:-$HOME/.oh-my-zsh/custom}/plugins/zsh-syntax-highlighting" ] || git clone https://github.com/zsh-users/zsh-syntax-highlighting "${ZSH_CUSTOM:-$HOME/.oh-my-zsh/custom}/plugins/zsh-syntax-highlighting" --depth=1

# Install uv, starship, docker
sh -c "$(curl -fsSL https://astral.sh/uv/install.sh)"
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.4/install.sh | bash
# node + npx (needed by claude-mem install below, and by the herdr mods)
export NVM_DIR="$HOME/.nvm"
[ -s "$NVM_DIR/nvm.sh" ] && \. "$NVM_DIR/nvm.sh"
command -v npx >/dev/null || nvm install --lts

# Bun and AI CLIs (moved from install_dotfiles.sh)
echo "[+] Installing Bun and AI CLIs..."

if ! command -v claude &>/dev/null; then
  echo "  - Installing Claude Code CLI..."
  curl -fsSL https://claude.ai/install.sh | bash || true
else
  echo "  [✓] claude CLI is installed"
fi

if ! command -v rtk &>/dev/null; then
  echo "  - Installing RTK CLI..."
  curl -fsSL https://raw.githubusercontent.com/rtk-ai/rtk/refs/heads/master/install.sh | sh || true
else
  echo "  [✓] rtk CLI is installed"
fi

if ! command -v graphify &>/dev/null; then
  if command -v uv &>/dev/null; then
    echo "  - Installing graphifyy via uv..."
    uv tool install graphifyy || true
  fi
else
  echo "  [✓] graphify CLI is installed"
fi

if command -v uv &>/dev/null; then
  echo "  - Installing browser-use via uv..."
  uv tool install --python 3.12 --upgrade --force browser-use || true
  tmp="$(mktemp)"; browser-use skill 2>/dev/null | python3 "${DOTFILES_DIR}/tools/filter_browser_use_skill.py" > "$tmp" && [ -s "$tmp" ] && mv "$tmp" "${DOTFILES_DIR}/skills/browser-use/SKILL.md"; rm -f "$tmp"
fi

if ! command -v bun &>/dev/null && [ ! -f "${HOME}/.bun/bin/bun" ]; then
  echo "  - Installing Bun..."
  curl -fsSL https://bun.sh/install | bash || true
else
  echo "  [✓] bun is installed"
fi
if [ -f "${HOME}/.bun/bin/bun" ]; then
  mkdir -p "${HOME}/.local/bin"
  ln -sf "${HOME}/.bun/bin/bun" "${HOME}/.local/bin/bun"
fi

if command -v claude &>/dev/null; then
  echo "[+] Ensuring Claude Code plugins are installed..."

  echo "  - Registering and installing claude-mem plugin..."
  claude plugin marketplace add thedotmack/claude-mem 2>/dev/null || true
  claude plugin install claude-mem@thedotmack 2>/dev/null || true
fi

if [ -f "${CM_BIN}" ] && [ "$(head -c2 "${CM_BIN}")" = '#!' ]; then
  mv "${CM_BIN}" "${CM_BIN}.old-wrapper"
  echo "  - Moved old claude-mem shell wrapper -> ${CM_BIN}.old-wrapper"
fi
if command -v npx &>/dev/null; then
  echo "  - Installing claude-mem launcher and disabling its telemetry..."
  npx --yes claude-mem install </dev/null || true
  npx --yes claude-mem telemetry disable </dev/null || true
else
  echo "  [!] npx missing: nvm step failed; fix it and re-run this script for claude-mem" >&2
fi

# herdr-tasks needs bun (installed above)
install_herdr_tasks

# herdr-chat fork (Antigravity ACP provider + unified Ctrl+T launcher)
HERDR_CHAT_REPO="https://github.com/dobraga/herdr-chat.git"
if command -v herdr-app &>/dev/null && command -v hc &>/dev/null && command -v node &>/dev/null; then
  if [ ! -d "${HERDR_CHAT_DIR}/.git" ]; then
    echo "  - Cloning dobraga/herdr-chat -> ${HERDR_CHAT_DIR}..."
    mkdir -p "$(dirname "${HERDR_CHAT_DIR}")"
    git clone "${HERDR_CHAT_REPO}" "${HERDR_CHAT_DIR}" || true
  else
    echo "  [✓] herdr-chat repo present at ${HERDR_CHAT_DIR}"
  fi
  if [ -x "${HERDR_CHAT_DIR}/install.sh" ] && [ -d "${HERDR_HOME}" ]; then
    "${HERDR_CHAT_DIR}/install.sh" --only-chat --no-subagents || true
  else
    echo "  [!] herdr-chat skipped: Herdr home missing; re-run install_packages.sh after install_dotfiles.sh" >&2
  fi
else
  echo "  [!] herdr-chat skipped: needs herdr-app, hc and node" >&2
fi

# Update and clean packages
sudo apt upgrade -y
sudo apt dist-upgrade -y
sudo apt autoremove -y
sudo apt autoclean -y

# Default python
uv python install --default --preview-features python-install-default

# uses F keys
echo "options hid_apple fnmode=2" | sudo tee /etc/modprobe.d/hid_apple.conf


echo "[+] Checking environment dependencies..."
for cmd in uv jq rtk graphify agy claude bun; do
  if command -v "$cmd" &>/dev/null; then
    echo "  [✓] $cmd is installed"
  else
    echo "  [!] $cmd is NOT installed (recommended)"
  fi
done
