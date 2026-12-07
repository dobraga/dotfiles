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
