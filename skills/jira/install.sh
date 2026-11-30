#!/usr/bin/env bash
# Install the Atlassian CLI (acli) on Linux, macOS and Windows (Git Bash / MSYS / Cygwin / WSL).
# Source: https://developer.atlassian.com/cloud/acli/guides/install-acli/
# Usage: ./install.sh        (re-run to update)
set -euo pipefail

case "$(uname -s)" in
  Linux*) os=linux bin=acli ;;
  Darwin*) os=darwin bin=acli ;;
  MINGW* | MSYS* | CYGWIN*) os=windows bin=acli.exe ;;
  *) echo "unsupported OS: $(uname -s)" >&2; exit 1 ;;
esac

case "$(uname -m)" in
  x86_64 | amd64) arch=amd64 ;;
  arm64 | aarch64) arch=arm64 ;;
  *) echo "unsupported arch: $(uname -m)" >&2; exit 1 ;;
esac

# macOS: Homebrew is the documented route when available.
if [ "$os" = darwin ] && command -v brew > /dev/null; then
  brew tap atlassian/homebrew-acli
  brew install acli
  acli --version
  exit 0
fi

url="https://acli.atlassian.com/${os}/latest/acli_${os}_${arch}/${bin}"
dest="${ACLI_INSTALL_DIR:-$HOME/.local/bin}"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

echo "downloading $url"
curl -fSL "$url" -o "$tmp/$bin"
chmod +x "$tmp/$bin"
"$tmp/$bin" --version > /dev/null # sanity check before replacing anything

mkdir -p "$dest"
mv "$tmp/$bin" "$dest/$bin"
echo "installed: $dest/$bin"

case ":$PATH:" in
  *":$dest:"*) ;;
  *) echo "add to PATH: export PATH=\"$dest:\$PATH\"" ;;
esac

"$dest/$bin" --version
echo "next: acli jira auth login"
