# Dotfiles

Personal configuration files for a productive development environment on Linux (WSL2).

## Features

- **Shell**: Zsh with Oh My Zsh, autosuggestions, and syntax highlighting
- **Prompt**: Starship for a fast, customizable prompt
- **Tools**: Modern CLI replacements (bat, exa, ripgrep, ytop)
- **Version Management**: asdf for Rust
- **Python**: uv for fast Python package management

## Installation

### 1. Clone the repository

```sh
git clone https://github.com/dobraga/dotfiles.git ~/src/dotfiles
cd ~/src/dotfiles
```

### 2. Run the installation script

```sh
bash install_packages.sh
bash install_nvdia.sh
bash install_dotfiles.sh
```

`install_packages.sh` installs everything; `install_dotfiles.sh` only links and generates config and is safe to re-run after `git pull`.

This will install:
- FiraCode Nerd Font
- asdf version manager
- Rust and cargo tools (bat, exa, ytop, ripgrep)
- uv (Python package installer)
- Starship prompt
- Oh My Zsh with plugins
- Claude Code CLI, RTK, and user MCP servers
- Herdr config, custom mods, and [`dobraga/herdr-chat`](https://github.com/dobraga/herdr-chat) (native chat UI for Antigravity, Claude Code, and Codex with unified `Ctrl+T` launcher)
- Symlinks (`ln`) for `.zshrc`, `.gitconfig`, `starship.toml`, `kitty`, and shared Claude Code & Antigravity config (`skills/`, `rules/`, `hooks/`, `AGENTS.md`, `statusline.py`, `.claude/settings.json`)

### Windows (native, no WSL)

```powershell
irm https://raw.githubusercontent.com/dobraga/dotfiles/master/bootstrap.ps1 | iex
# or, from a clone:  pwsh -File install.ps1 [-SkipPackages] [-SkipFont] [-SkipTerminal]
```

`-SkipPackages` runs only the config part (links and generated files).

| Linux | Windows |
|-------|---------|
| apt / cargo / curl installers | winget (`git`, `pwsh`, starship, uv, jq, ripgrep, bat, eza, bottom, fnm, bun) |
| zsh + oh-my-zsh (`.zshrc`) | PowerShell + PSReadLine (`windows/profile.ps1`, dot-sourced from `$PROFILE`) |
| kitty (`kitty/`) | Windows Terminal: FiraCode Nerd Font + Alucard scheme |
| nvm | fnm |
| `ln -s` | directory junctions (no admin) + generated files |
| `~/.claude/settings.json` symlink | **generated** from `.claude/settings.json` (hooks run via Git Bash with explicit `python`/`bash`); re-run `install.ps1` after editing it |
| `~/.gitconfig` symlink | `~/.gitconfig` `[include]`s `.gitconfig` + `windows/gitconfig` |

Herdr: the app (official Windows installer), config files symlinked (needs Developer Mode, else copied), `herdr-mods` junctioned into `~/.config/herdr-app/mods`, and `herdr-chat` (experimental on Windows). The `herdr-tasks` login service is Linux/macOS-only: run `herdr-tasks daemon` by hand.

Remote server as localhost (WSL-like): `windows/ssh-autoforward.ps1 <ssh-host>` forwards every port the server starts listening on to this PC's `localhost`, and drops it when the listener stops (key/agent auth required).

- **How:** one `ssh` streams `ss -ltn` from the server every 3 s; each new port gets its own `ssh -N -L port:localhost:port` (Win32-OpenSSH has no ControlMaster), killed when the port goes away. Ports below 1024 and `9333` (the browser tunnel below) are skipped; override with `-MinPort`, `-Exclude`, `-Only`. A port already in use on this PC is skipped with a warning.
- **At logon:** register a scheduled task running `pwsh -NoProfile -WindowStyle Hidden -File windows\ssh-autoforward.ps1 <ssh-host>` (task `Herdr ssh autoforward`). It must be unattended, so the key needs no passphrase or must be loaded in the Windows `ssh-agent`.

Main PC browser for a remote server: `windows/main-pc-browser.ps1 -Server <ssh-host> -Brave -Install` lets agents on the server (browser-use, `BU_CDP_URL=http://127.0.0.1:9333`) drive **your everyday Brave** on this PC, with its tabs and logins.

- **How:** a logon task (`Herdr main PC browser`) keeps two things alive: Brave started with `--remote-debugging-port=9333` (no `--user-data-dir`, so it is your normal profile) and `ssh -R 127.0.0.1:9333:127.0.0.1:9333 <ssh-host>`, so the server's `127.0.0.1:9333` reaches Brave. Everything is loopback; nothing listens on the network. It opposes the autoforward (`-R` here, `-L` there), which is why `9333` is excluded there.
- **Install:** close Brave completely first (a Brave already open without the port ignores the flag), then `-Uninstall` followed by `-Brave -Install`. Without `-Brave` it drives a dedicated Chrome profile instead. `-PrintOnly` shows the commands without running anything. Log: `%LOCALAPPDATA%\HerdrBrowser\main-pc-browser.log` (ends with `brave: ok`; `brave-without-port` means a Brave without the port is still open).
- **Security:** while the tunnel is up, any program on the server can drive all your Brave tabs and logins. Run `-Uninstall` and stop the tunnel's `ssh.exe` to cut it.
- The registered task points at the script path it was installed from; reinstall after moving the repo.
- **Server side:** point browser-use at the tunnel once (every agent and task there reads this file):
  ```sh
  f=~/.config/browser-harness/agent-workspace/.env; grep -qxF 'BU_CDP_URL=http://127.0.0.1:9333' "$f" 2>/dev/null || printf '\nBU_CDP_URL=http://127.0.0.1:9333\n' >> "$f"
  ```
  Optional, so sshd drops dead tunnels within 45 s (otherwise the tunnel only returns after the old session times out, which can take hours after the PC sleeps; applies to every ssh session there):
  ```sh
  printf 'ClientAliveInterval 15\nClientAliveCountMax 3\n' | sudo tee /etc/ssh/sshd_config.d/50-herdr-tunnel.conf && sudo systemctl reload ssh
  ```
  The same `.env` must **not** contain a `BU_CDP_WS=` line: it is a direct WebSocket to some Chrome (e.g. the server's own on 9222) and wins over `BU_CDP_URL`, so the agent silently drives the wrong browser. If the tabs listed are not yours, `sed -i '/^BU_CDP_WS=/d' "$f"` and `browser-use --reload`.
  Check from the server: `curl -s http://127.0.0.1:9333/json/version` prints the browser version and a `ws://127.0.0.1:9333/...` URL. While this PC is off or asleep, browser-use on the server fails at once with "BU_CDP_URL=http://127.0.0.1:9333 refused the connection".

Not ported: kitty, karabiner, NVIDIA, Antigravity hooks (skills/rules are shared), rtk.

### 3. Local environment secrets

Create or link your private `.env` (not tracked in Git) if needed:

```sh
ln -s ~/src/dotfiles/.env ~/.env
```

## Configuration

### Zsh Aliases

| Alias | Command |
|-------|---------|
| `py` | `clear && python` |
| `g` | `git` |
| `gp` | `git push` |
| `gc` | `git commit -m` |
| `gst` | `git status` |
| `m` | `make` |
| `d` | `docker` |
| `dc` | `docker-compose` |
| `top` | `ytop` |
| `cat` | `bat` |
| `ls` | `exa --icons --git` |
| `ll` | `exa -l --icons --git` |

### Starship Prompt

Minimal configuration with package module enabled. Custom error symbol (`x`) for failed commands.

### Git

Default branch set to `main`.

## Claude Code & Antigravity Integration

Shared configuration (`skills/`, `rules/`, and universal `AGENTS.md`) across Claude Code and Antigravity CLI:
- `skills/`: Shared workflows and runbooks (e.g. grill-me, impeccable, python-setup)
- `rules/`: Shared coding guidelines (e.g. python.md)
- `AGENTS.md`: Universal agent instructions natively supported by both Claude Code and Antigravity
- Statuslines: Dedicated statusline scripts tailored for Claude Code (`.claude/statusline.py`) and Antigravity (`.gemini/statusline.py`)

## Requirements

- Linux (tested on WSL2)
- Zsh
- Git
