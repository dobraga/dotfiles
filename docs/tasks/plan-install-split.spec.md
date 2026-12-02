# Spec: install split (packages install, dotfiles configure)

Plan: [plan-install-split.md](plan-install-split.md)

Abbreviations: **P** = `install_packages.sh`, **D** = `install_dotfiles.sh`, **I** = `install.ps1`,
**IP** = function `Install-Packages` in I (new), **SD** = function `Set-Dotfiles` in I (new). No new files are created.
Terms: Herdr = the Herdr desktop terminal app (`herdr-app`); herdr-mods = its mod repo cloned to `~/src/herdr-mods`;
dg-tasks = the Tasks mod, whose `herdr-tasks` scheduler needs bun; herdr-chat = chat UI fork cloned to `~/src/herdr-chat`;
revu = the local review CLI in `tools/revu` (see `herdr-app/README.md`).
Line numbers are from the working tree on 2026-12-02. P and D carry uncommitted edits (`git diff`: D:89-90 npx
warning, P:71-74 nvm/node block); this spec is based on that working tree, not on `HEAD`.

## Context

### Callers and references (`git grep -n 'install_(dotfiles|packages)'`, `install\.ps1`)
- `readme.md:25-27` run order: `install_packages.sh`, `install_nvdia.sh`, `install_dotfiles.sh`. `readme.md:42-45` Windows: `bootstrap.ps1` or `pwsh -File install.ps1 [-SkipPackages] [-SkipFont] [-SkipTerminal]`.
- `bootstrap.ps1:12-20` installs Git + pwsh via winget, clones the repo, runs `install.ps1 @args`. Stays as is (it must run before pwsh exists).
- `herdr-app/README.md:10` "cloned to `~/src/herdr-mods` by `install_dotfiles.sh`" (wrong after the split); `:124` `bash install_packages.sh && bash install_dotfiles.sh` (still right); `:155` re-run D for layouts (right); `:156` re-run P for Tasks (right); `:157` "herdr-chat missing: ... re-run `install_dotfiles.sh`" (wrong after the split).
- `tools/revu/bin/revu:20` "Install bun or run install_dotfiles.sh" (wrong after the split: bun moves to P).
- `windows/gitconfig:1`, `windows/profile.ps1:1` mention "the ~/.gitconfig / $PROFILE stubs that install.ps1 writes" (still true in spirit; leave).
- Old plans in `docs/tasks/` cite D/P line numbers; historical, not updated.
- No CI (`.github/` absent). No test in `tests/` covers the install scripts. `shellcheck` and `pwsh` are not installed here; `docker` is.
- External: `~/src/herdr-mods/install.sh` (`--no-tasks` links every mod; `dg-tasks` links that mod and installs the herdr-tasks CLI + login service, needs `bun`). `~/src/herdr-chat/install.sh --only-chat --no-subagents` copies mods into the Herdr home and edits the on-screen layout (`install/app.sh:24-41`).

### Evaluation: what D does today (`install_dotfiles.sh`, 307 lines, `set -e`)
| lines | block | kind |
|---|---|---|
| D:7-16 | vars, banner | - |
| D:18-27 | Claude Code CLI `curl claude.ai/install.sh \| bash` | **install (misplaced)** |
| D:29-35 | rtk `curl ... \| sh` | **install (misplaced)** |
| D:37-45 | graphify `uv tool install graphifyy` | **install (misplaced)** |
| D:47-50 | browser-use `uv tool install --upgrade --force` on every run | **install (misplaced)**, not idempotent (reinstalls each run) |
| D:51-52 | regenerate `skills/browser-use/SKILL.md` from `browser-use skill` | generated repo file tied to the installed version; **bug**: the `>` redirect truncates SKILL.md even when `browser-use` fails (`\|\| true` hides it) |
| D:55-61 | bun `curl bun.sh/install \| bash` | **install (misplaced)**; **ordering bug**: P:25 `install_herdr_tasks` needs bun, which only D installs, so on a fresh machine (P then D) herdr-tasks is skipped |
| D:62-65 | link `~/.bun/bin/bun` into `~/.local/bin` | install wiring (goes with bun) |
| D:67-75 | `claude plugin marketplace add` / `plugin install claude-mem` | **install (misplaced)** |
| D:77-84 | move old claude-mem shell wrapper aside | install wiring (precondition of D:85-88) |
| D:85-91 | `npx --yes claude-mem install`, `telemetry disable`; else warns to run P | **install (misplaced)** (`npx --yes` downloads); the warning already shows the P-before-D dependency |
| D:93-104 | merge `claude-mem/settings.json` into `~/.claude-mem/settings.json` | config (needs `~/.claude-mem`, created by the P step) |
| D:106-108 | chmod hooks/statuslines | config |
| D:110-112 | mkdir `~/.gemini`, `~/.claude`, `~/.local/bin` | config (third `mkdir -p ~/.local/bin`, also D:63, D:79: duplication) |
| D:117-131 | `link_path` helper | config |
| D:133-159 | links: skills, rules, hooks, settings.json, AGENTS.md, statuslines; legacy `rm -f` D:151-152 | config |
| D:161-195 | merge `.gemini/settings.json` into antigravity-cli settings (python heredoc) | config |
| D:197-201 | `merge_hooks.py` for Antigravity hooks | config |
| D:203-216 | revu: chmod, link into `~/.local/bin`, `bun merge-configs.ts`, `claude mcp add -s user revu` | config (needs bun + claude from P) |
| D:218-229 | link .zshrc, .gitconfig, starship.toml, kitty, karabiner (macOS) | config |
| D:232-252 | Herdr: `link_herdr` (a copy of `link_path` with a different backup dir: duplication), keys/settings/layouts | config |
| D:253-260 | `git clone dobraga/herdr-mods` | **install (misplaced)**; **duplicate** of P:17-21 |
| D:261-262 | `herdr-mods/install.sh --no-tasks` (links every mod) | config (needs the clone) |
| D:263-273 | link herdr-chat keys and per-mod `data/*/settings.json` | config |
| D:276-290 | clone `dobraga/herdr-chat` + run its `install.sh` | **install (misplaced)**: tool clone + installer |
| D:293-295 | remove stray project-level symlinks | config cleanup (legacy) |
| D:297-305 | "is installed" status for uv jq rtk graphify agy claude bun | install report; belongs at the end of P |

Error handling in D: `set -e`, but almost every external call ends in `|| true`, so failures are silent. Idempotency: links are idempotent (`ln -sfn`, backup only for non-links); browser-use reinstall and SKILL.md rewrite are not.

### Evaluation: what P does today (`install_packages.sh`, 87 lines, no `set -e`)
| lines | block | notes |
|---|---|---|
| P:3-6 | FiraCode Nerd Font zip into `~/.fonts`, `fc-cache` | re-downloads every run (no guard) |
| P:9 | `apt install -y kitty` | ok |
| P:12 | Herdr app `curl \| sh` | re-runs (acts as update; acceptable) |
| P:16-25 | `install_herdr_tasks`: clone herdr-mods, `install.sh dg-tasks` | needs bun, installed later by D (ordering bug, see D:55) |
| P:28-30 | rustup `curl \| sh`, `cargo install bat exa ytop ripgrep` | rustup installer is interactive (no `-y`); exa/ytop unmaintained (Windows already uses eza/bottom) |
| P:32-45 | commented-out neovim, lazygit, lunarvim | **dead code** |
| P:48-55 | Docker apt repo + packages | `apt install` at P:48 and P:55 lack `-y` (prompts) |
| P:58-59 | `usermod -aG docker`; `su - ${USER}` | **bug**: `su -` opens a login shell and blocks the script until it exits |
| P:62 | `apt install -y zsh` | ok |
| P:63 | starship installer | prompts for confirmation (no `-y`) |
| P:64 | oh-my-zsh installer | **bug**: default `RUNZSH=yes` ends with `exec zsh`, so the script stops here on a fresh machine; it also replaces `~/.zshrc` (D relinks it afterwards, backing up) and runs `chsh` itself |
| P:65-66 | `git clone` zsh plugins | fail (noisy, harmless) on re-run |
| P:69-74 | uv installer, nvm installer, `nvm install --lts` (uncommitted) | ok; node/npx needed by D:85 and D:279 |
| P:77-80 | apt upgrade/dist-upgrade/autoremove/autoclean | ok |
| P:83 | `chsh -s zsh` | **config (misplaced)**: shell wiring; prompts for a password every run |
| P:84 | `uv python install --default` | install, ok |
| P:87 | `hid_apple fnmode=2` into `/etc/modprobe.d` | system config (sudo); kept in P (see Decisions) |

Error handling in P: none (no `set -e`, no checks), every step runs even after failures. P never puts `~/.local/bin` on `PATH`, so tools installed there (uv, claude, rtk) are not found later in the same run on a fresh machine.

### Ordering dependencies between P and D (after the split)
- D needs from P: `bun` (D:207-211 revu merge), `claude` (D:212-214 mcp add), `~/.claude-mem` (D:95), `~/src/herdr-mods` (D:262), `python3`.
- P needs from D: nothing, except that herdr-chat's installer skips when the Herdr home is missing (D:287 guard `[ -d "${HERDR_HOME}" ]`); see Risks. The tracked `herdr-app/layouts/main-folders.json` already contains the herdr-chat blocks (`chat-agents`/`chat-menu`), so the linked layout is right regardless of order.
- Neither script calls the other. Run order: P, then D. D prints one hint line naming P when any of these is missing: `bun` (merge-configs), `claude` (revu MCP), `~/.claude-mem`, `~/src/herdr-mods`; each guarded by `command -v`/`-d`; hint text avoids the words matched by V2 (same pattern as today's D:90).

### Evaluation: Windows (`install.ps1`, 446 lines; `bootstrap.ps1`, 20 lines)
There is **no pair** of ps1 scripts: one `install.ps1` does both, with `-SkipPackages` (skips winget, uv, Herdr app) but still clones herdr-mods/herdr-chat and registers the claude plugin under `-SkipPackages`.
| lines | block | kind |
|---|---|---|
| I:18-99 | vars (`$Marker = 'Managed by dotfiles install.ps1'`), helpers: Write-*, Test-Cmd, ConvertTo-Posix, Update-SessionPath, Backup-Item, New-DirLink, Test-DeveloperMode, New-FileLink, Set-ManagedFile | shared |
| I:104-141 | winget packages, `uv python install`, `uv tool install graphifyy` | install |
| I:142 | Update-SessionPath | shared |
| I:144-169 | user PATH in the registry (`~/.local/bin` first, Git `usr\bin` last) | config (env wiring) |
| I:171-194 | FiraCode font download + per-user registration | install |
| I:196-231 | Windows Terminal settings merge | config |
| I:233-248 | PowerShell profile stubs + 5.1 execution policy | config |
| I:250-268 | `~/.gitconfig` include + `gh auth setup-git` | config |
| I:270-353 | Claude: skills/rules/hooks junctions, CLAUDE.md, generated settings.json, revu bash shim | config |
| I:296-297 | `$bashExe` from git (used by config I:298-332, I:361 and install I:426-430) | shared |
| I:355-358 | `claude plugin marketplace add` / `plugin install claude-mem` | **install (misplaced)** |
| I:359-363 | `claude mcp add -s user revu` | config |
| I:366-372 | Antigravity skills/rules junctions | config |
| I:377-386 | Herdr vars; Herdr app `irm ... \| iex` | install |
| I:388-402 | Developer Mode note; Herdr keys/settings/layouts/data links | config |
| I:404-408 | `git clone herdr-mods` | **install (misplaced)** |
| I:409-413 | junction each mod | config |
| I:415-422 | herdr-tasks CLI link + `.cmd` shim | install (Linux does this inside `install.sh dg-tasks` in P) |
| I:424-434 | `git clone herdr-chat` + its installer | **install (misplaced)** |
| I:435 | "restart Herdr" note | config |
| I:437-445 | dependency status | install report |
Parity gaps (not fixed here): Windows installs no Claude Code CLI, rtk, browser-use or claude-mem npx launcher.

## Target structure

### `install_packages.sh` (keeps today's order; one new block)
1. Header: "Installs every package and tool. Run before install_dotfiles.sh, which only links config." Then `DOTFILES_DIR=...` (as D:7) and `export PATH="$HOME/.local/bin:$HOME/.bun/bin:$HOME/.cargo/bin:$PATH"`, `mkdir -p "$HOME/.local/bin"`, and the variables P now needs, copied with D's current values: `HERDR_HOME="${HOME}/.config/herdr-app"` (D:233; D has no `HERDR_APP_HOME` override, do not add one), `HERDR_CHAT_REPO`, `HERDR_CHAT_DIR` (D:277-278), `CM_BIN` (D:80). P does **not** need `HERDR_MODS_DIR`: its clone lives in `install_herdr_tasks` with its own `local mods_dir="$HOME/src/herdr-mods"` (P:17, unchanged), and the moved herdr-chat block never references it. `HERDR_MODS_DIR`/`HERDR_MODS_REPO` stay in D (D:254-255; row 11 deletes only the clone, and `HERDR_MODS_REPO` goes with it). `tools/filter_browser_use_skill.py` already exists and is only called.
2. Font (guarded), kitty, Herdr app, (the `install_herdr_tasks` function definition stays; its **call** moves to step 6).
3. Rust (+cargo tools), Docker (+ docker group, no `su -`), zsh, starship, oh-my-zsh + plugins.
4. uv, nvm + node (P:69-74).
5. New block "Bun and AI CLIs" (from D): bun (+ `~/.local/bin/bun` link), claude, rtk, graphify, browser-use (+ SKILL.md regen), claude plugin claude-mem, old-wrapper move, `npx claude-mem install` + telemetry.
6. `install_herdr_tasks` call (now after bun), then herdr-chat clone + installer (from D:276-290; after node and herdr-app). The block keeps both of its guards verbatim: the outer `command -v herdr-app && command -v hc && command -v node` (D:279) and the inner `[ -x "${HERDR_CHAT_DIR}/install.sh" ] && [ -d "${HERDR_HOME}" ]` (D:287). Only D's enclosing `if [ -d "${HERDR_SRC}" ]` (D:234) is dropped. Each guard gets an `else` note (see T1).
7. apt upgrade block, `uv python install --default`, `hid_apple fnmode`.
8. Status loop (from D:297-305), last.

### `install_dotfiles.sh` (config only, sudo-free, safe to re-run after `git pull`)
Same order as today minus the moved blocks: header ("Links and generates config. Run install_packages.sh first."), vars, claude-mem settings merge, chmod, dirs, `link_path` (gains an optional backup-dir argument, replacing `link_herdr`), AI agent links, Antigravity merges, revu, shell/git/starship/kitty/karabiner links, **`chsh` to zsh (moved from P:83, guarded)**, Herdr config links, mods link (`install.sh --no-tasks` only when `~/src/herdr-mods/install.sh` exists, else a hint to run P), legacy cleanup, done banner.

### Windows: one `install.ps1`, two functions (user decision, revu round 2: option A)
No new files. Lines 1-16 (`#Requires -Version 7`, help, `param(...)`) keep their content; only the help text may name the two functions. Layout, top to bottom:
1. Helpers I:18-99 unchanged (`$Marker` byte-identical), plus one new helper `function Get-GitBash` returning the path computed today at I:296-297 (or `$null`).
2. Script-level vars moved up from their sections, because a variable assigned inside a function is local to it: `$HerdrSrc`, `$HerdrHome`, `$HerdrBak`, `$herdrExe` (I:378-381), `$modsDir` (I:405), `$chatDir` (I:425), `$tasksCli` (I:417).
3. `function Install-Packages {` (body indented 2 spaces; its closing `}` is its only column-0 `}`): winget + uv + graphify (I:107-140 body), `Update-SessionPath`, font (I:174-194, still inside `if (-not $SkipFont)`), Herdr app (I:382-386, condition without `-and -not $SkipPackages`), claude plugin (I:357-358 inside `if (Test-Cmd claude)`, else `Write-Note` that the Claude CLI is missing), herdr-mods clone (I:406-408), herdr-tasks shims (I:418-422), herdr-chat (I:426-434 with `$bashExe = Get-GitBash`).
4. `function Set-Dotfiles {`: PATH registry (I:146-169), Windows Terminal (I:196-231, still inside `if (-not $SkipTerminal)`), profiles (I:237-248), git (I:253-268), Claude config (I:273-353, with `$bashExe = Get-GitBash` replacing I:296-297), revu MCP (I:359-363 inside `if (Test-Cmd claude)`, as today), Antigravity (I:369-372), Herdr: Developer Mode note + config links (I:388-402), mod junctions (I:409-413, only when `Test-Path "$modsDir\.git"`, else `Write-Note` to run install.ps1 without `-SkipPackages`), restart note (I:435).
5. Main: banner (I:101-102); `if (-not $SkipPackages) { Install-Packages }`; `Update-SessionPath`; `Set-Dotfiles`; status (I:440-446) unchanged, last.

`-SkipFont`/`-SkipTerminal` keep working (script params are readable inside functions). Behaviour change, only from the moved installs: with `-SkipPackages` the font, claude plugin registration, herdr-mods clone, herdr-tasks shims and herdr-chat no longer run (they ran before). herdr-chat now runs before the Herdr config links instead of after.
**Gotcha:** do not re-indent here-string bodies when wrapping code in a function. The gitconfig here-string (I:254-259) keeps its content lines as they are and its closing `"@` at column 0, which PowerShell requires.

## Mapping table (old -> new)
| # | old | block | new |
|---|---|---|---|
| 1 | D:18-27 | Claude Code CLI | P step 5 |
| 2 | D:29-35 | rtk | P step 5 |
| 3 | D:37-45 | graphify | P step 5 |
| 4 | D:47-52 | browser-use + SKILL.md regen | P step 5; regen writes a temp file and replaces SKILL.md only if non-empty |
| 5 | D:55-65 | bun + `~/.local/bin/bun` link | P step 5 (before the `install_herdr_tasks` call) |
| 6 | D:67-75 | claude plugin claude-mem | P step 5 |
| 7 | D:77-91 | old-wrapper move, `npx claude-mem install`/telemetry | P step 5 (after nvm); else-branch says "npx missing: nvm step failed" |
| 8 | D:93-104 | claude-mem settings merge | D (stays) |
| 9 | D:106-229 | chmod, dirs, links, Antigravity merges, revu, shell links | D (stays); single `mkdir -p ~/.local/bin` |
| 10 | D:232-252, 263-273 | Herdr config links, `link_herdr` | D (stays); `link_herdr` -> `link_path src dst "${HERDR_HOME}/.backups"` |
| 11 | D:253-260 | herdr-mods clone | deleted (P:17-21 already clones) |
| 12 | D:261-262 | `install.sh --no-tasks` (mod links) | D (stays), guarded with a hint |
| 13 | D:276-290 | herdr-chat clone + installer | P step 6 |
| 14 | D:293-295 | legacy cleanup | D (stays) |
| 15 | D:297-305 | status loop | P step 8 |
| 16 | P:3-6 | font | P (guard: skip when `~/.fonts/FiraCodeNerdFont*` exists) |
| 17 | P:25 | `install_herdr_tasks` call | P step 6 |
| 18 | P:28-30 | rust | P (`-s -- -y`, skip rustup when `cargo` exists) |
| 19 | P:32-45 | commented neovim/lazygit/lunarvim | deleted |
| 20 | P:48, P:55 | docker apt installs | P (`-y`) |
| 21 | P:59 | `su - ${USER}` | deleted |
| 22 | P:63-66 | starship, oh-my-zsh, plugins | P (`-- -y`; `RUNZSH=no KEEP_ZSHRC=yes CHSH=no`; skip clones when the dir exists) |
| 23 | P:83 | `chsh -s zsh` | D (guarded, `\|\| true`) |
| 24 | P:84, P:87 | uv python, fnmode | P (stay) |
| 25 | new | `PATH` export | P top |
| 26 | I:18-99; I:296-297 | helpers; git bash lookup | I top (unchanged); new `Get-GitBash` helper |
| 27 | I:378-381, 405, 417, 425 | Herdr/mods/chat/tasks paths | I script-level vars |
| 28 | I:104-141, 171-194, 355-358, 382-386, 404-408, 415-434 | installs | IP |
| 29 | I:144-169, 196-353, 359-372, 388-402, 409-413, 435 | config | SD |
| 30 | I:437-445 | status | I main, last (unchanged) |
| 31 | `bootstrap.ps1` | winget Git/pwsh + clone | unchanged |

## Task detail

### T1: move Linux install blocks into P (owns P, D)
Line numbers refer to the pre-T1 files; locate blocks by name. T1 owns mapping rows 1-8, 11-15, 17, 23, 25 (T3 owns 9-10; T2 owns 16, 18-22). Apply them exactly. Move blocks verbatim (keep their echo lines and `|| true`), except: row 4 regen becomes
`tmp="$(mktemp)"; browser-use skill 2>/dev/null | python3 "${DOTFILES_DIR}/tools/filter_browser_use_skill.py" > "$tmp" && [ -s "$tmp" ] && mv "$tmp" "${DOTFILES_DIR}/skills/browser-use/SKILL.md"; rm -f "$tmp"`;
row 12 guard `if [ -x "${HERDR_MODS_DIR}/install.sh" ]; then ...; else echo "  [!] ~/src/herdr-mods missing: run install_packages.sh" >&2; fi`;
row 13 keeps both guards verbatim (Target structure step 6); add an `else` note to the outer one ("herdr-chat skipped: needs herdr-app, hc and node") and to the inner one ("herdr-chat skipped: Herdr home missing; re-run install_packages.sh after install_dotfiles.sh");
row 23 `if command -v zsh >/dev/null && [ -t 0 ] && [ "$(realpath "$(getent passwd "$USER" | cut -d: -f7)")" != "$(realpath "$(command -v zsh)")" ]; then chsh -s "$(command -v zsh)" || true; fi` (compares `realpath` of both so `/bin/zsh` vs `/usr/bin/zsh` does not fire every run; skipped when stdin is not a tty; Linux only; `getent` is absent on macOS, so wrap in the `uname -s` = Linux check).
In D, add exactly the four hints listed in "Ordering dependencies between P and D", one `echo "  [!] ... run install_packages.sh first" >&2` each, as the `else` of the existing guard: `bun` missing (revu merge-configs, D:209), `claude` missing (revu MCP, D:212), `~/.claude-mem` missing (settings merge, D:95), `~/src/herdr-mods/install.sh` missing (mod links, row 12 above). Hint text must not contain `HERDR_CHAT` or `bun.sh/install` (V2). Update D's header comment (D:3) to "config only". Do not change anything else in D (that is T3).

### T2: make P re-runnable and non-blocking (owns P)
Rows 16, 18-22 (T2 owns exactly these): the guards and flags listed in the mapping table; delete P:32-45 and `su - ${USER}`. Keep P without `set -e` (each step independent, as today).

### T3: simplify D (owns D)
Rows 9-10 (T3 owns exactly these): `link_path` takes an optional third argument `backup_dir`; when set, back up to `${backup_dir}/${dst#${HERDR_HOME}/}.<timestamp>` (today's `link_herdr` behaviour), else to `${dst}.bak` as today. The existing rmdir branch applies to both paths, the backup suffix is `%Y%m%d%H%M%S`, and `mkdir -p "$(dirname "$bak")"` runs before moving. Delete `link_herdr`; replace its calls. The `~/.local/bin` mkdir: after T1 the single-path `mkdir -p "${HOME}/.local/bin"` lines (D:63, D:79) are gone with their blocks, so D keeps only the three-path line `mkdir -p "${GEMINI_HOME}" "${CLAUDE_HOME}" "${HOME}/.local/bin"` (D:112), unchanged; T3 adds no single-path mkdir (V6 checks both).

### T4: regroup install.ps1 into Install-Packages and Set-Dotfiles (owns I only)
Rows 26-30, per "Target structure / Windows". Move code verbatim into the two functions (re-indent 2 spaces, except here-string bodies and their closing `"@`); keep CRLF line endings on every line (`.gitattributes`: `*.ps1 text eol=crlf`; V10 checks it); do not change `#Requires`, the `param` block, helpers or `$Marker`; create no file. The main block is exactly `if (-not $SkipPackages) { Install-Packages }`, `Update-SessionPath`, `Set-Dotfiles` (each on its own line, column 0), then the status loop. Help text (I:3-9): `-SkipPackages` "skips Install-Packages (only links/config)".

### T5: docs and messages (owns `readme.md`, `herdr-app/README.md`, `tools/revu/bin/revu`)
- `readme.md` after the Linux commands: one line "`install_packages.sh` installs everything; `install_dotfiles.sh` only links and generates config and is safe to re-run after `git pull`." Windows block, after the `pwsh -File install.ps1` line: "`-SkipPackages` runs only the config part (links and generated files)."
- `herdr-app/README.md:10` -> "by `install_packages.sh`"; `:157` -> "re-run `install_packages.sh`".
- `tools/revu/bin/revu:20` -> "Install bun or run install_packages.sh."

## Tests
- T1: n/a for unit tests (no test covers install scripts); V1-V4, plus V13 (edge case: failing `browser-use` keeps SKILL.md).
- T2: V1, V5. T3: V1, V6, V7 (happy path: two runs in a temp `HOME`; edge: second run backs up nothing).
- T4: n/a (no pwsh here); V8-V11 static; live run on Windows is Manual 3.
- T5: V12.

## Verification
Run every `rg` below as `command rg` (or `~/.cargo/bin/rg`). In agent Bash sessions a hook rewrites plain `rg` calls and silently changes results: while planning, plain `rg -e 'uv (tool|python) ' install_dotfiles.sh` returned nothing (exit 1) while `command rg` found D:41 and D:50.
- **V1** `bash -n install_packages.sh && bash -n install_dotfiles.sh && echo SYNTAX_OK` prints SYNTAX_OK. Optional: `command -v shellcheck >/dev/null && shellcheck -S error install_packages.sh install_dotfiles.sh` (not installed here: report `not run`).
- **V2** (no install left in D; patterns anchored to command position so hint text does not match) `command rg -n -e '^\s*(curl|wget|npx|brew|cargo install|npm (i|install)|git clone) ' -e '^\s*(uv (tool|python) |claude plugin |sudo )' -e '^\s*apt(-get)? ' -e 'HERDR_CHAT' -e 'bun\.sh/install' install_dotfiles.sh` returns nothing (exit 1).
- **V3** (all moved into P) `for p in 'claude.ai/install.sh' 'rtk-ai/rtk' 'uv tool install graphifyy' 'install --python 3.12 --upgrade --force browser-use' 'filter_browser_use_skill.py' 'bun.sh/install' 'claude plugin marketplace add thedotmack/claude-mem' 'claude plugin install claude-mem@thedotmack' 'npx --yes claude-mem install' 'claude-mem telemetry disable' 'old-wrapper' 'dobraga/herdr-chat.git' 'only-chat --no-subagents' 'for cmd in uv jq rtk graphify agy claude bun'; do command rg -qF -- "$p" install_packages.sh || echo "MISSING $p"; done` prints nothing.
- **V4** (order in P) `f() { command rg -n -m1 -e "$1" install_packages.sh | cut -d: -f1; }; [ "$(f 'bun\.sh/install')" -lt "$(f '^install_herdr_tasks$')" ] && [ "$(f 'nvm install --lts')" -lt "$(f 'npx --yes claude-mem install')" ] && [ "$(f 'nvm install --lts')" -lt "$(f 'herdr-chat\.git')" ] && [ "$(f 'releases\.herdr\.dev')" -lt "$(f 'herdr-chat\.git')" ] && [ "$(f 'astral\.sh/uv')" -lt "$(f 'graphifyy')" ] && [ "$(f 'claude\.ai/install\.sh')" -lt "$(f 'claude plugin install')" ] && echo ORDER_OK` prints ORDER_OK.
- **V5** (P re-runnable) `! command rg -n -e '^\s*su - ' -e '^# (curl|sudo|tar|rm|LAZYGIT|LV_BRANCH)' install_packages.sh && [ -z "$(command rg -n '(apt|apt-get) install' install_packages.sh | command rg -v -e ' -y')" ] && command rg -q 'RUNZSH=no' install_packages.sh && command rg -q 'KEEP_ZSHRC=yes' install_packages.sh && echo P_OK` prints P_OK (the second clause lists `apt`/`apt-get install` lines lacking `-y`; it must be empty, so it cannot pass vacuously on a pipeline error: also check `command rg -c '(apt|apt-get) install' install_packages.sh` is at least 1). The word `chsh` is forbidden in P, comments included: `command rg -c 'chsh' install_packages.sh || true` prints nothing and `command rg -c 'chsh' install_dotfiles.sh` prints 1 or more.
- **V6** (D simplified) `! command rg -n 'link_herdr' install_dotfiles.sh && ! command rg -n '^\s*mkdir -p "\$\{HOME\}/\.local/bin"$' install_dotfiles.sh && [ "$(command rg -cF 'mkdir -p "${GEMINI_HOME}" "${CLAUDE_HOME}" "${HOME}/.local/bin"' install_dotfiles.sh)" = 1 ] && echo D_OK` prints D_OK (no single-path `~/.local/bin` mkdir left; the three-path line D:112 kept once, as T3 says).
- **V7** (D idempotent and confined to `$HOME`; safe: D is sudo-free after T1/T3) precondition `T=$(mktemp -d); [ "$(HOME=$T bun -e 'console.log(require("os").homedir())')" = "$T" ]` (else report V7 `not run`; [UNVERIFIED] that bun honours `HOME`). Then: `g() { git status --porcelain -- . ':!.claude/hooks/notify.log*' ':!skills/.agent-usage.json'; }; B=$(g); HOME=$T bash install_dotfiles.sh >"$T/r1.log" 2>&1 </dev/null && HOME=$T bash install_dotfiles.sh >"$T/r2.log" 2>&1 </dev/null && ! command rg -q 'Backed up' "$T/r2.log" && [ "$B" = "$(g)" ] && [ -L "$T/.claude/skills" ] && [ -L "$T/.config/herdr-app/settings.json" ] && echo IDEMPOTENT_OK` prints IDEMPOTENT_OK. Confinement evidence: `$T/.claude.json` lists `revu` when `claude` is on PATH (`command rg -q revu "$T/.claude.json"`). Do not compare mtimes of the real `~/.claude.json` / `~/.claude/settings.json`: Claude Code rewrites them on its own (lessons.md). The `chsh` guard needs the login shell to be zsh already (it is: `getent passwd $USER` -> `/usr/bin/zsh`). V7 needs `bun` on PATH (precondition above) and `</dev/null` keeps `chsh` from blocking; it does not cover the claude-mem merge or the mods link (check those in Manual 1). Remove `$T` afterwards.
- **V13** (T1 edge: failing browser-use keeps SKILL.md; needs the regen snippet on one line in P, as T1 gives it) `T=$(mktemp -d); mkdir -p "$T/bin" "$T/repo/tools" "$T/repo/skills/browser-use"; printf '#!/bin/sh\nexit 1\n' > "$T/bin/browser-use"; chmod +x "$T/bin/browser-use"; cp tools/filter_browser_use_skill.py "$T/repo/tools/"; printf 'keep\n' > "$T/repo/skills/browser-use/SKILL.md"; cp "$T/repo/skills/browser-use/SKILL.md" "$T/orig"; snip=$(command rg -m1 -F 'tmp="$(mktemp)"; browser-use skill' install_packages.sh); [ -n "$snip" ] && PATH="$T/bin:$PATH" DOTFILES_DIR="$T/repo" bash -c "$snip"; cmp -s "$T/orig" "$T/repo/skills/browser-use/SKILL.md" && echo SKILL_KEPT_OK; rm -rf "$T"` prints SKILL_KEPT_OK (the filter prints 0 bytes on empty input, checked while planning, so `[ -s ]` blocks the `mv`).
- **V8** (no install outside IP) `awk '/^function Install-Packages/{skip=1} skip&&/^}/{skip=0; next} !skip' install.ps1 | command rg -n -i -e 'winget ' -e 'Invoke-WebRequest' -e 'Invoke-RestMethod' -e '\birm\b' -e 'git clone' -e 'uv (tool|python) ' -e 'claude plugin ' -e 'Expand-Archive' -e 'install\.sh'` returns nothing (exit 1). Not vacuous: if IP is missing, the installs are printed and matched.
- **V9** (all installs inside IP) `ip=$(awk '/^function Install-Packages/,/^}/' install.ps1); [ -n "$ip" ] && for p in 'winget install' 'uv python install' 'uv tool install' 'FiraCode.zip' 'releases.herdr.dev/app/install.ps1' 'claude plugin install claude-mem@thedotmack' 'dobraga/herdr-mods.git' 'herdr-tasks.cmd' 'dobraga/herdr-chat.git'; do printf '%s' "$ip" | command rg -qF -- "$p" || echo "MISSING $p"; done` prints nothing.
- **V10** (wiring, no new files, CRLF kept; `install.ps1` is CRLF per `.gitattributes` `*.ps1 eol=crlf`, so checks run on a CR-stripped copy) `n=$(tr -d '\r' < install.ps1); [ "$(wc -l < install.ps1)" = "$(command rg -c '\r$' install.ps1)" ] && [ "$(printf '%s\n' "$n" | head -1)" = '#Requires -Version 7' ] && diff <(git show HEAD:install.ps1 | tr -d '\r' | sed -n '/^param(/,/^)/p') <(printf '%s\n' "$n" | sed -n '/^param(/,/^)/p') && [ "$(printf '%s\n' "$n" | command rg -c '^function (Install-Packages|Set-Dotfiles) \{$')" = 2 ] && printf '%s\n' "$n" | command rg -q '^function Get-GitBash' && printf '%s\n' "$n" | command rg -q '^if \(-not \$SkipPackages\) \{ Install-Packages \}$' && printf '%s\n' "$n" | command rg -q '^Set-Dotfiles$' && [ "$(command rg -cF "'Managed by dotfiles install.ps1'" install.ps1)" = 1 ] && [ ! -e install_packages.ps1 ] && [ ! -e install_dotfiles.ps1 ] && [ ! -e windows/lib.ps1 ] && git diff --quiet -- bootstrap.ps1 && echo PS_WIRING_OK` prints PS_WIRING_OK (run in bash for `<( )`; the param diff and CRLF count were dry-run on today's file: both pass).
- **V11** (PowerShell parse) only if `pwsh` exists or the image `mcr.microsoft.com/powershell` is already pulled (do not pull without the person's OK, Q5; otherwise report `not run`): `pwsh -NoProfile -c '$e=$null; [void][System.Management.Automation.Language.Parser]::ParseFile((Resolve-Path install.ps1),[ref]$null,[ref]$e); if($e){$e; exit 1}; "PARSE_OK"'` prints PARSE_OK (in docker: `docker run --rm -v "$PWD":/w -w /w mcr.microsoft.com/powershell pwsh ...`).
- **V12** (docs) `! command rg -n 'by .install_dotfiles\.sh.' herdr-app/README.md && command rg -q 'herdr-chat missing.*install_packages\.sh' herdr-app/README.md && command rg -q 'install_packages\.sh' tools/revu/bin/revu && command rg -qF 'only links and generates config' readme.md && command rg -qF 'runs only the config part' readme.md && echo DOCS_OK` prints DOCS_OK.

## Assumptions
- [UNVERIFIED] bun's `os.homedir()` honours `HOME` (checked by V7's precondition; if false V7 is `not run` and becomes a manual step).
- [UNVERIFIED] The oh-my-zsh installer honours `RUNZSH=no KEEP_ZSHRC=yes CHSH=no` and the starship installer accepts `-y` (documented upstream; checked only on a fresh machine: Manual steps).
- [UNVERIFIED] The Herdr app installer creates `~/.config/herdr-app`; if not, herdr-chat is skipped on the first P run and the note asks for a second P run (Manual steps).
- [ACK] Wrapping I's sections verbatim in two functions keeps behaviour, given that variables shared across sections are script-level (Target structure step 2) and `$bashExe` comes from `Get-GitBash` in each function. Empirical test: V10, V11 (if available) and Manual 3.

## Manual steps (for the person)
1. Linux, existing machine: `bash install_dotfiles.sh` twice; second run prints no "Backed up" line; Claude Code, Antigravity and Herdr still load their config.
2. Linux, fresh VM/container (optional): `bash install_packages.sh && bash install_dotfiles.sh && bash install_packages.sh` completes without prompts or stopping at oh-my-zsh; `herdr-tasks service status` is active; herdr-chat present after the third command.
3. Windows: `pwsh -File install.ps1 -SkipPackages` (only Set-Dotfiles runs: no winget, no clone, no font) then `pwsh -File install.ps1`; both finish; `~/.claude/settings.json` regenerated with no new `.bak` on the second run; Herdr shows the mods and the herdr-chat tab.

## Todo
- [x] T1 Linux install blocks moved into P (V1-V4, V13)
- [x] T2 P re-runnable (V1, V5)
- [x] T3 D simplified (V1, V6; V7 or `not run` with reason)
- [x] T4 install.ps1 regrouped into Install-Packages / Set-Dotfiles (V8-V10; V11 or `not run`)
- [x] T5 docs and messages (V12)
- [ ] Manual 1: Linux existing machine re-run
- [ ] Manual 2: Linux fresh machine (optional)
- [ ] Manual 3: Windows run

## As built at close
Verification run at HEAD fd025ea (working tree, uncommitted). Results: V1 pass (`bash -n` OK; shellcheck not installed, not run), V2 pass, V3 pass, V4 pass, V5 pass, V6 pass, V7 pass (temp HOME under scratchpad, two runs, no "Backed up" on run 2, git status unchanged, `.claude.json` lists revu), V8 pass, V9 pass, V10 pass, V11 not run (no pwsh, image `mcr.microsoft.com/powershell` not pulled; Q5), V12 pass, V13 pass.

Deviations from the plan:
- `HERDR_CHAT_REPO` is assigned next to the herdr-chat block in `install_packages.sh`, not in the header.
- zsh plugin clone guard uses `${ZSH_CUSTOM:-$HOME/.oh-my-zsh/custom}`.
- Windows readme sentence is added as prose after the code fence, not inside it.
- `install.ps1` section banners were dropped during the regroup.
- T1 was reviewed by revu with no Blocker or Major findings.

Not tested live: `install.ps1` on Windows; `install_packages.sh` on a fresh machine; Manual 1-3 pending. Status: awaiting manual steps (open boxes: Manual 1-3).
