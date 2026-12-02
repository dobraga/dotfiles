#!/usr/bin/env bash
# Install font
curl -OL https://github.com/ryanoasis/nerd-fonts/releases/download/v3.1.1/FiraCode.zip
unzip FiraCode.zip -d ~/.fonts
rm FiraCode.zip
fc-cache -f -v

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
install_herdr_tasks

# Install Rust
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source $HOME/.cargo/env
cargo install bat exa ytop ripgrep

# Install neovim
# curl -LO https://github.com/neovim/neovim/releases/latest/download/nvim-linux64.tar.gz
# sudo rm -rf /opt/nvim
# sudo tar -C /opt -xzf nvim-linux64.tar.gz
# rm nvim-linux64.tar.gz

# Install lazygit
# LAZYGIT_VERSION=$(curl -s "https://api.github.com/repos/jesseduffield/lazygit/releases/latest" | grep -Po '"tag_name": "v\K[^"]*')
# curl -Lo lazygit.tar.gz "https://github.com/jesseduffield/lazygit/releases/latest/download/lazygit_${LAZYGIT_VERSION}_Linux_x86_64.tar.gz"
# tar xf lazygit.tar.gz lazygit
# sudo install lazygit /usr/local/bin

# Install lunarvim
# LV_BRANCH='release-1.3/neovim-0.9' bash <(curl -s https://raw.githubusercontent.com/LunarVim/LunarVim/release-1.3/neovim-0.9/utils/installer/install.sh)

# Install Docker
sudo apt install ca-certificates curl gnupg

sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg   
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt update
sudo apt install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

## Docker sem sudo
sudo usermod -aG docker ${USER}
su - ${USER}

# Install zsh
sudo apt install -y zsh
sh -c "$(curl -fsSL https://starship.rs/install.sh)"
sh -c "$(curl -fsSL https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/master/tools/install.sh)"
git clone https://github.com/zsh-users/zsh-autosuggestions ${ZSH_CUSTOM:-~/.oh-my-zsh/custom}/plugins/zsh-autosuggestions --depth=1
git clone https://github.com/zsh-users/zsh-syntax-highlighting ${ZSH_CUSTOM:-~/.oh-my-zsh/custom}/plugins/zsh-syntax-highlighting --depth=1

# Install uv, starship, docker
sh -c "$(curl -fsSL https://astral.sh/uv/install.sh)"
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.4/install.sh | bash
# node + npx (needed by claude-mem install in install_dotfiles.sh, and by the herdr mods)
export NVM_DIR="$HOME/.nvm"
[ -s "$NVM_DIR/nvm.sh" ] && \. "$NVM_DIR/nvm.sh"
command -v npx >/dev/null || nvm install --lts

# Update and clean packages
sudo apt upgrade -y
sudo apt dist-upgrade -y
sudo apt autoremove -y
sudo apt autoclean -y

# ZSH default
chsh -s "$(which zsh)"
uv python install --default --preview-features python-install-default

# uses F keys
echo "options hid_apple fnmode=2" | sudo tee /etc/modprobe.d/hid_apple.conf
