#!/usr/bin/env bash
# Installs Chrome and Brave (official apt repos) and their CDP user units.
# chrome-cdp is enabled and started; brave-cdp is installed but NOT enabled
# (on demand: systemctl --user start brave-cdp / stop brave-cdp).
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
unit_dir="$HOME/.config/systemd/user"

sudo apt-get update
sudo apt-get install -y curl ca-certificates gpg

# Chrome repo
curl -fsSL https://dl.google.com/linux/linux_signing_key.pub \
  | gpg --dearmor | sudo tee /usr/share/keyrings/google-chrome.gpg >/dev/null
echo "deb [arch=amd64 signed-by=/usr/share/keyrings/google-chrome.gpg] https://dl.google.com/linux/chrome/deb/ stable main" \
  | sudo tee /etc/apt/sources.list.d/google-chrome.list >/dev/null

# Brave repo
sudo curl -fsSLo /usr/share/keyrings/brave-browser-archive-keyring.gpg \
  https://brave-browser-apt-release.s3.brave.com/brave-browser-archive-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/brave-browser-archive-keyring.gpg] https://brave-browser-apt-release.s3.brave.com/ stable main" \
  | sudo tee /etc/apt/sources.list.d/brave-browser-release.list >/dev/null

sudo apt-get update
apt-cache policy google-chrome-stable brave-browser
sudo apt-get install -y google-chrome-stable brave-browser

mkdir -p "$unit_dir"
install -m 644 "$here/browsers.slice" "$here/chrome-cdp.service" "$here/brave-cdp.service" "$unit_dir/"

sudo loginctl enable-linger "$USER"
systemctl --user daemon-reload
systemctl --user enable --now chrome-cdp
echo "brave-cdp installed, not enabled. Start on demand: systemctl --user start brave-cdp"
