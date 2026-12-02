# Plan: install split (packages install, dotfiles configure)

Status: awaiting manual steps. Verified by static checks and a temp-HOME run (spec V1-V10, V12, V13 pass; V7 pass; V11 not run: no pwsh, image not pulled). NOT tested live: install.ps1 untested on Windows; install_packages.sh not run live (no fresh machine); Manual 1-3 pending (see spec Manual steps). Shellcheck not installed (V1 optional part not run). Revised after revu round 2 (Windows option A).

## Scope
- **Repo / branch:** dotfiles, `master` (branch first if the person wants a PR).
- **Goal:** every install (apt, winget, curl|sh installers, uv/npm/npx/cargo, claude plugins, git clones of tools) lives in the
  packages part; the dotfiles part only links, copies and generates config, creates directories and wires the shell.
- **Linux:** `install_packages.sh` (installs), `install_dotfiles.sh` (config only). **Windows:** the single `install.ps1`
  is regrouped into two functions, `Install-Packages` and `Set-Dotfiles`; no new files; `bootstrap.ps1` unchanged.
- **Docs/messages:** `readme.md`, `herdr-app/README.md`, `tools/revu/bin/revu` (one hint line).
- **Terms:** Herdr = desktop terminal app; herdr-mods / herdr-chat = its mod repo and chat fork, cloned under `~/src`;
  dg-tasks = Tasks mod whose `herdr-tasks` scheduler needs bun; revu = local review CLI in `tools/revu`.
- Based on the **working tree**: both `.sh` files carry uncommitted edits (nvm/node block, npx warning).

## Diagrams
```mermaid
flowchart LR
  subgraph Linux
    P[install_packages.sh<br/>apt, rust, docker, zsh, uv, node,<br/>bun, claude, rtk, graphify, browser-use,<br/>claude-mem, herdr-app, herdr-mods+tasks, herdr-chat] --> D[install_dotfiles.sh<br/>links, merges, revu MCP,<br/>mod links, chsh]
  end
  subgraph Windows
    B[bootstrap.ps1] --> I[install.ps1]
    I -->|unless -SkipPackages| IP[function Install-Packages]
    I --> SD[function Set-Dotfiles]
    IP -.->|git, bun, herdr-mods clone| SD
  end
  P -.->|provides bun, claude, claude-mem home, herdr-mods clone| D
```

## Decisions
- Execution uses the stated defaults of Q1, Q2, Q4, Q5 and Q6 unless the user answers otherwise at the gate (spec: Task detail)
- Linux run order is packages then dotfiles; neither script calls the other; dotfiles prints one hint naming the packages script for each of its four needs (`bun`, `claude`, `~/.claude-mem`, `~/src/herdr-mods`) (spec: Ordering dependencies between P and D)
- Move from D to P: Claude CLI, rtk, graphify, browser-use, bun, claude plugin, claude-mem launcher, herdr-chat, status loop; drop D's duplicate herdr-mods clone (spec: Mapping table)
- P keeps its own herdr-mods path inside `install_herdr_tasks`; the moved herdr-chat block keeps its herdr-app/hc/node and Herdr-home guards (spec: Target structure)
- In P, bun goes before the `install_herdr_tasks` call; this fixes today's fresh-machine skip of herdr-tasks (spec: Evaluation: what D does today)
- browser-use SKILL.md regen moves with browser-use and writes through a temp file, so a failed run no longer empties it (spec: Task detail)
- `chsh` moves from P to D, guarded (realpath compare, skipped without a tty); D stays sudo-free (spec: Mapping table)
- `hid_apple fnmode` and the docker group stay in P: they need sudo (spec: Mapping table)
- P gets non-blocking, re-runnable installers: `RUNZSH=no KEEP_ZSHRC=yes CHSH=no`, `-y` flags, guards, no `su -`, dead comments removed (spec: Evaluation: what P does today)
- `link_herdr` folds into `link_path` with an optional backup-dir argument (spec: Task detail)
- Windows (user decision, option A): one `install.ps1`; installs (incl. the misplaced claude plugin, herdr-mods/herdr-chat clones, herdr-tasks shims, font) go into `Install-Packages`, config into `Set-Dotfiles`; helpers, `param`, `#Requires -Version 7` and `$Marker` unchanged; `-SkipPackages` skips only `Install-Packages` (spec: Target structure)

## Alternatives considered
- **D calls P (or P calls D):** rejected. P needs sudo and network; D must stay cheap to re-run after `git pull`.
- **Linux single `install.sh` with `packages|dotfiles|all` subcommands (as Windows now):** rejected by default (Q6).
  For: one entry point, parallel with Windows. Against: the requirement names the two files; readme, `herdr-app/README.md`
  (4 places) and the revu hint name them; on Windows the single file pays off because both parts share ~80 lines of helpers,
  while P needs none of D's helpers (`link_path`, merges); a default `all` would run sudo/network on a casual config re-run;
  merging is a larger diff than this plan's moves.
- **Windows: split into `install_packages.ps1` + `install_dotfiles.ps1` + `windows/lib.ps1`:** rejected by the user (revu):
  three new files, dot-source `$PSScriptRoot` pitfalls, and nothing here can run PowerShell to verify it.
- **Move fnmode to D:** rejected. It is a sudo system file, not a dotfile; D stays sudo-free.

## Non-goals
- Windows parity (Claude CLI, rtk, browser-use, claude-mem launcher are not installed on Windows today).
- Replacing exa/ytop, adding `set -e` to P, or touching `install_nvdia.sh` and `bootstrap.ps1`.
- The legacy `rm -f ~/.claude/CLAUDE.md` in D:151 (it deletes a file something else writes there; separate issue).
- Updating line references in old plans under `docs/tasks/`.

## Risks
- Plan is based on the uncommitted working tree; rollback by `git restore` would lose those edits (Q1).
- `install_packages.sh` and `install.ps1` cannot be run here (sudo, network, no `pwsh`): static checks only; live runs are
  manual steps. Validated by static checks only, NOT tested live.
- Windows behaviour change, only from the moved installs: `-SkipPackages` now also skips the font, claude plugin
  registration, herdr-mods clone, herdr-tasks shims and herdr-chat (they ran before); herdr-chat now runs before the
  Herdr config links. `-SkipFont`/`-SkipTerminal` unchanged.
- Wrapping PowerShell sections in functions makes their variables local; shared paths move to script level and
  `$bashExe` comes from a `Get-GitBash` helper [ACK], checked by V10 and Manual 3. `install.ps1` is CRLF: edits keep CRLF.
- herdr-chat's installer skips when the Herdr home is missing; on a fresh Linux machine P may need a second run after D.
  [UNVERIFIED] whether the Herdr app installer creates `~/.config/herdr-app` (manual step 2).
- `chsh` in D may prompt on every run if `getent` and `command -v zsh` name different paths; the guard compares `realpath`.
- A Bash hook in agent sessions rewrites plain `rg` and changes results; every check uses `command rg` (spec: Verification).

Step 0 (before the Task Table): commit the current edits to the two `.sh` files per Q1 (orchestrating session).

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 Move Linux install blocks from dotfiles into packages | med | mid | Modify `install_packages.sh`; Modify `install_dotfiles.sh` | - | A | spec V1, V2, V3, V4, V13 pass |
| T2 Make install_packages.sh non-blocking and re-runnable | low | cheap | Modify `install_packages.sh` | T1 | B | spec V1, V5 pass |
| T3 Fold link_herdr into link_path in install_dotfiles.sh | low | cheap | Modify `install_dotfiles.sh` | T1 | B | spec V1, V6 pass; V7 pass or `not run` (precondition failed) |
| T4 Regroup install.ps1 into Install-Packages and Set-Dotfiles | med | mid | Modify `install.ps1` | - | A | spec V8, V9, V10 pass; V11 pass or `not run` |
| T5 Update readme, Herdr README and revu hint | low | cheap | Modify `readme.md`; Modify `herdr-app/README.md`; Modify `tools/revu/bin/revu` | T1, T4 | B | spec V12 pass |
| T6 Verify, set Status, archive | low | cheap | Modify `docs/tasks/plan-install-split.md`; Modify `docs/tasks/plan-install-split.spec.md` (+ their `archive/` paths) | T1-T5 | C | every V passes or is `not run` with reason; `python3 -I skills/plan-tasks/archive_plan.py docs/tasks/plan-install-split.md` exits 0, or Status says "awaiting manual steps" while a `- [ ]` box is open |

T6 runs every check and Verification command from the spec, ticks only Todo boxes it proved, sets Status (what is verified,
what is NOT tested live), writes `## As built`, and archives only if all checks passed (live manual boxes block it until ticked).

## Rollback
- Before execution, commit the current uncommitted edits to the two `.sh` files (Q1); then the plan's work is one commit:
  `git revert <sha>`, or before committing
  `git restore install_packages.sh install_dotfiles.sh install.ps1 readme.md herdr-app/README.md tools/revu/bin/revu`.
- No files are created; nothing outside the repo changes during execution (V7 and V13 run in temp dirs).

## Open questions
- **Q1:** Commit the current uncommitted edits (`install_dotfiles.sh` npx warning, `install_packages.sh` nvm block) before T1, so rollback is a clean revert? Default: yes.
- **Q2:** `chsh` to D and `hid_apple fnmode` kept in P (sudo): ok? Alternative: keep `chsh` in P. Default: as planned.
- **Q4:** Keep the browser-use SKILL.md regen in P (tied to the installed version, default) or make it a D step?
- **Q5:** May the verify task pull `mcr.microsoft.com/powershell` to parse-check `install.ps1` (V11)? Default: no, report `not run`.
- **Q6:** Merge Linux into one `install.sh` with `packages|dotfiles|all` subcommands, like Windows? Recommendation: no, keep the two files (Alternatives considered); default: two files.

Resolved at revu round 2: Windows layout (old Q3, M14) = option A, single `install.ps1`; PowerShell 5.1 (old M8) is moot, `#Requires` unchanged.

Spec: [plan-install-split.spec.md](plan-install-split.spec.md)
