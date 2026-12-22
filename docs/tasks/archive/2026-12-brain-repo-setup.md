# Brain: own repo, claude-mem consolidated into the wiki, idempotent setup

Status: Done (T1-T7 implemented 2026-12-19, closed in dotfiles 2026-12-22; manual checks not run)

## Goal
Brain lives in its own repo with history, hooks still fast. Every claude-mem note is promoted to wiki pages, recorded as skipped, or recorded as blocked (credentials or health data, kept out of the wiki). `brain setup` builds a vault like ours and never changes what exists. The hybrid-search eval is re-run on the consolidated wiki with a larger gold set, closing plan-brain-hybrid-search's open eval.

## Approach
- **Order move → consolidate → setup**; consolidating first would leave its new code outside the history, and the gated move changes no behaviour, so consolidation code is written once in its final home.
- **History kept, same folder layout** in the new repo; the never-committed plugin starts in the import commit.
- **Consolidation in Rust** (`brain consolidate imports`): per-project batches, one headless Claude run each, every note promoted, skipped or blocked. Not through the inbox: it duplicates 20 MB of raw notes.
- **Import stays one-shot:** the hooks capture every session since 2026-12-18. Skipped notes stay in raw (local, git-ignored).
- **Privacy is a lint rule**; **setup creates only what is missing**, diffs on request, never applies them.

## Steps
- T1 New repo with crate history, plugin, plans, unit templates, backup
- T2 Repoint links, marketplace, Herdr tasks; pass gates; clean dotfiles
- T3 Import consolidation command, contract, privacy lint rule
- T4 Pilot two batches; ignore raw imports
- T5 Run all remaining batches with chat server stopped; reindex
- T6 Larger retrieval gold set; re-run the hybrid eval
- T7 `brain setup`, templates, config vault path, idempotency tests

## Tests
- V1 New repo holds crate history, plugin, plans; tests pass.
- V2 Links and scheduled tasks use the new repo; speed gate passes.
- V3 Import command and privacy rule tested.
- V4 Pilot recorded, lint clean, raw imports git-ignored.
- V5 All 270 notes decided, lint clean, index rebuilt.
- V6 24-query gold set; eval gives a verdict.
- V7 Setup twice is byte-identical; creates nothing on our vault.
- Manual: approve the pilot pages before T5.
- Manual: new Claude and agy sessions show the briefing.
- Manual: the next Herdr nightly run succeeds.

## Risks
- About 67 headless Claude runs over several hours [ACK].
- A few sessions between the claude-mem snapshot (2026-12-18 19:01) and the first hook capture are missed (accepted).
- Herdr may rewrite its task file mid-edit.

## Open questions
- Gate Z2: gate T5 (the ~67-run consolidation) on your approval of the T4 pilot pages, recorded in chat before T5 starts.
- Personal material (health plans, relocation, money): topic-level pages only? Default: yes; values and health details blocked.
- A pointer file in dotfiles? Default: no; settings name the new path.
- Z3: defer the `[paths] brain_dir` config key and its hook-path config parsing (keep env `BRAIN_DIR` and `setup --vault <dir>` only; hooks never parse config.toml)? Default: yes, defer; it removes the hook-latency risk.

---

# Spec

Terms: brain = personal LLM-maintained wiki and its Rust CLI; NR = new repo `/home/dobraga/src/brain`; DF = this repo `/home/dobraga/src/dotfiles`; C = `crates/brain` (crate, same path in DF and NR); P = `plugins/brain` (plugin folder, untracked in DF); BRAIN_DIR = `/home/dobraga/Documents/obsidian_vault/vault/publish/5 - Brain` (the wiki, untracked in the vault repo); vault repo = `/home/dobraga/Documents/obsidian_vault/vault` (origin on GitHub); BRAIN_STATE = `~/.local/state/brain`; launcher = `P/bin/brain` (execs `~/.local/share/brain/brain-rs`); brain-rs = symlink to `C/target/release/brain`; installed brain = `~/.local/bin/brain` (symlink to the launcher); agy link = `~/.gemini/config/plugins/brain` (symlink to `P/agy`); marketplace = Claude plugin marketplace `brain-local` (`~/.claude/plugins/known_marketplaces.json` and DF `.claude/settings.json` extraKnownMarketplaces); Herdr tasks file = `/home/dobraga/.config/herdr-app/data/tasks/tasks.json` (tasks `brain-daily-notes`, `brain-nightly-ingest`, `brain-weekly-lint`); claude-mem = the separate memory plugin, DB `~/.claude-mem/claude-mem.db`; snapshot = `~/.local/share/brain/backups/claude-mem.db.pre-brain` (2026-12-18 19:01); imports = the 270 notes `BRAIN_DIR/raw/imports/claude-mem/<project>/<YYYY>-W<ww>.md`, one per project and ISO week (session summaries plus decision/feature/bugfix observation titles, redacted); import manifest = `BRAIN_DIR/_meta/ingestion/claude-mem-import.json`; consolidation manifest = `BRAIN_DIR/_meta/ingestion/claude-mem-consolidation.json` (new, Decision 5); frozen archive = `~/.local/share/brain/backup/plugins-brain-python-20261218.tar.gz` (last Python plugin, holds `cm_export.py`); oracle = frozen Python plugin extracted by `C/parity/oracle.sh`; speed gate = `C/parity/bench.py --gate` (hook median ≤ 10 ms, max RSS ≤ 8192 KB); retrieval eval = `C/parity/retrieval_eval.py` with gold set `C/parity/retrieval_eval.json`; maintainer = the headless `claude -p` run that `consolidate.rs` spawns; batch = the import notes given to one maintainer run; knowledge page = `concepts/`, `entities/`, `comparisons/`, `queries/` pages plus `me.md`; operational page = `AGENTS.md`, `SCHEMA.md`, `index.md`, `log.md`; managed template = a setup file shipped by NR whose later edits are offered as a diff (AGENTS.md, SCHEMA.md, unit files); seed file = created once, never compared (me.md, index.md, log.md, config.toml); llama-server / llama-embed / brain-api = the three user units (`~/.config/systemd/user/*.service`); filter-repo = `git-filter-repo` run by `uvx`; plan-brain-hybrid-search = open plan in DF `docs/tasks/` (moves to NR in T1); plan-brain = open plan in the vault repo `docs/tasks/plan-brain.md`; part letters in Decisions 1 and 14 (not the crate path C): A = consolidate claude-mem, B = move to NR, C = `brain setup` (order B, A, C); inbox = the queue of pending session notes in `BRAIN_STATE/inbox.db` (`brain inbox ...`); observation types = claude-mem rows: session summaries and decision/feature/bugfix observations are kept, per-tool-call discovery/change/refactor observations are not; observer chatter = notes where claude-mem's observer only comments on its own tooling; agy = the Antigravity CLI whose hooks brain also captures; Herdr = the terminal workspace whose scheduled tasks run the brain jobs; briefing = the context text the session-start hook prints; chat server = `llama-server.service` plus `brain-api.service`.

## Scope
- **Repos:** DF `main` (this plan, deletions, one settings edit); NR (created by T1, branch `main`); vault repo, only `.gitignore` and untracked `publish/5 - Brain/`. Absolute paths below are outside DF. T1 makes NR's import commit; workers make no other commit; the session commits NR, DF and the vault `.gitignore` at close.
- **Prerequisites:** DF HEAD `e4932d7`; `crates/brain/**` clean and tracked; `plugins/` untracked; `docs/tasks/plan-brain-hybrid-search.md` untracked; `docs/tasks/archive/2026-12-brain-{rust,inbox-sql}.md` tracked clean; `.claude/settings.json` modified (` M`, unrelated hunks: T2 edits only `:231-236`). Vault HEAD `6644532`, `.gitignore` modified (` M`, one line `publish/5 - Brain/_meta/index.json`), `publish/5 - Brain/` untracked. `/home/dobraga/src/brain` exists as an empty git repo (only `.git`, no commits, no remote; verified 2026-12-19). Tools: cargo, uv/uvx, python3, git, diff, `~/.local/bin/claude`, `systemctl --user`, `herdr-tasks`. Open plans: plan-brain-hybrid-search pins C files (`embed.rs`, `config.rs`, `index.rs`, `consolidate.rs`, `search.rs`, `main.rs`, `install.sh`, `config.example.toml`, `retrieval_eval.{py,json}`) and its V1/V4 use repo-relative `crates/brain/...` and `plugins` paths, valid in NR only after T1 moves it there; plan-plan-tasks-advisor, plan-plan-tasks-agents and plan-single-plan-file (all `checks pass`, awaiting archive) pin `.claude/settings.json` (no `advisorModel`, no `revu-plan.sh` hook, an approval sentence); T2 touches only the `brain-local` marketplace path there, so those checks keep passing; plan-brain-hybrid-search V3 runs `retrieval_eval.py --validate` and greps `hybrid search` in `log.md`: T6 changes the validator and the gold set together (still valid) and the consolidation only appends to `log.md`; plan-brain (vault) pins BRAIN_DIR layout and `SCHEMA.md` (read only here, never edited).
- **Create (NR):** whole tree by T1 (incl. `/home/dobraga/src/brain/README.md`, `/home/dobraga/src/brain/install.sh`, `/home/dobraga/src/brain/systemd/*.service`); `/home/dobraga/src/brain/scripts/repoint.sh` (T2); `crates/brain/src/imports.rs`, `plugins/brain/workflows/import-consolidate.md` (T3); `crates/brain/src/setup.rs`, `crates/brain/templates/vault/{AGENTS.md,SCHEMA.md,index.md,log.md,me.md}`, `crates/brain/templates/herdr-tasks.json`, `crates/brain/tests/setup.rs` (T7).
- **Edits to existing text:**
  - DF `.claude/settings.json:231-236` marketplace path (T2). behaviour change: yes.
  - NR `plugins/brain/bin/brain:5` install hint path; `plugins/.claude-plugin/marketplace.json:7` description (T1). behaviour change: no.
  - NR `crates/brain/install.sh:1-11` comments and a trailing NR path echo (T1). behaviour change: no.
  - NR `crates/brain/src/consolidate.rs:381-` `main`: one `imports` arm (T3). behaviour change: yes (new subcommand).
  - NR `crates/brain/src/lint.rs:617-739` `lint`: privacy rule (T3). behaviour change: yes (new errors).
  - NR `crates/brain/src/main.rs:24-36,68-79` one `setup` row and arm (T7); consolidate help row text (T3). behaviour change: yes.
  - NR `crates/brain/src/config.rs:51-57` `brain_dir` precedence, `:173-176` `Settings` gains `paths` (T7). behaviour change: yes.
  - NR `crates/brain/config.example.toml` new `[paths]` table (T7); `crates/brain/parity/retrieval_eval.py:38,72,74` counts (T6); `crates/brain/parity/retrieval_eval.json` (T6). behaviour change: yes.
  - Herdr tasks file: 9 path strings (T2). Vault `.gitignore`: one line (T4). behaviour change: yes.
  - Outside repos (T2): symlinks `/home/dobraga/.local/share/brain/brain-rs`, `/home/dobraga/.local/bin/brain`, `/home/dobraga/.gemini/config/plugins/brain`; `/home/dobraga/.claude/plugins/known_marketplaces.json` `brain-local` entry. T1 creates `/home/dobraga/.local/share/brain/backup/dotfiles-brain-20261219.tar.gz`. T5 rewrites `/home/dobraga/.local/state/brain/embeddings.db` (`brain index`). behaviour change: yes.
- **Delete (DF, T2):** `crates/brain/`, `plugins/`, `docs/tasks/plan-brain-hybrid-search.md`, `docs/tasks/archive/2026-12-brain-rust.md`, `docs/tasks/archive/2026-12-brain-inbox-sql.md`.

## Task Table
| task | effort | model | owns | depends on | group | check |
|---|---|---|---|---|---|---|
| T1 New repo with crate history, plugin, plans, unit templates, backup | medium | mid | Create `/home/dobraga/src/brain/**` (import commit; excluding `/home/dobraga/src/brain/scripts/repoint.sh`, owned by T2); Create `/home/dobraga/.local/share/brain/backup/dotfiles-brain-20261219.tar.gz` | - | g1 | V1 |
| T2 Repoint links, marketplace, Herdr tasks; pass gates; clean dotfiles | high | mid | Modify `.claude/settings.json`; Delete `crates/brain/**`, `plugins/**`, `docs/tasks/plan-brain-hybrid-search.md`, `docs/tasks/archive/2026-12-brain-rust.md`, `docs/tasks/archive/2026-12-brain-inbox-sql.md`; Create `/home/dobraga/src/brain/scripts/repoint.sh`; Modify `/home/dobraga/.local/share/brain/brain-rs`, `/home/dobraga/.local/bin/brain`, `/home/dobraga/.gemini/config/plugins/brain`, `/home/dobraga/.claude/plugins/known_marketplaces.json`, `/home/dobraga/.config/herdr-app/data/tasks/tasks.json` | T1 | g2 | V2 |
| T3 Import consolidation command, contract, privacy lint rule | high | mid | Create `/home/dobraga/src/brain/crates/brain/src/imports.rs`, `/home/dobraga/src/brain/plugins/brain/workflows/import-consolidate.md`; Modify `/home/dobraga/src/brain/crates/brain/src/consolidate.rs`, `/home/dobraga/src/brain/crates/brain/src/lint.rs`, `/home/dobraga/src/brain/crates/brain/src/main.rs` | T2 | g3 | V3 |
| T4 Pilot two batches; ignore raw imports in the vault | low | cheap | Modify `/home/dobraga/Documents/obsidian_vault/vault/.gitignore`; Modify `/home/dobraga/Documents/obsidian_vault/vault/publish/5 - Brain/**` (generated pages, log, consolidation manifest) | T3 | g4 | V4 |
| T5 Run all remaining batches with chat server stopped; reindex | low | cheap | Modify `/home/dobraga/Documents/obsidian_vault/vault/publish/5 - Brain/**` (generated); Modify `/home/dobraga/.local/state/brain/embeddings.db` | T4 | g5 | V5 |
| T6 Larger retrieval gold set; re-run the hybrid eval | medium | mid | Modify `/home/dobraga/src/brain/crates/brain/parity/retrieval_eval.json`, `/home/dobraga/src/brain/crates/brain/parity/retrieval_eval.py` | T5 | g6 | V6 |
| T7 `brain setup`, templates, config vault path, idempotency tests | high | mid | Create `/home/dobraga/src/brain/crates/brain/src/setup.rs`, `/home/dobraga/src/brain/crates/brain/templates/vault/AGENTS.md`, `/home/dobraga/src/brain/crates/brain/templates/vault/SCHEMA.md`, `/home/dobraga/src/brain/crates/brain/templates/vault/index.md`, `/home/dobraga/src/brain/crates/brain/templates/vault/log.md`, `/home/dobraga/src/brain/crates/brain/templates/vault/me.md`, `/home/dobraga/src/brain/crates/brain/templates/herdr-tasks.json`, `/home/dobraga/src/brain/crates/brain/tests/setup.rs`; Modify `/home/dobraga/src/brain/crates/brain/src/main.rs`, `/home/dobraga/src/brain/crates/brain/src/config.rs`, `/home/dobraga/src/brain/crates/brain/config.example.toml`, `/home/dobraga/src/brain/install.sh`, `/home/dobraga/src/brain/README.md` | T6 | g7 | V7 |
| T8 Verify and close: run verify_plan.py | low | cheap | Modify `docs/tasks/plan-brain-repo-setup.md` | T1, T2, T3, T4, T5, T6, T7 | g8 | `python3 -I /home/dobraga/.claude/skills/plan-tasks/verify_plan.py docs/tasks/plan-brain-repo-setup.md` exits 0 or 1 (run by the session; read-only except the plan, its spec and their archive/ paths) |

## Checks
```verify
V1: cd /home/dobraga/src/brain && test "$(git log --format=%s -- crates/brain | grep -c '^feat(brain)')" -ge 1 && git log --format=%s | grep -qx 'chore: import brain from dotfiles' && for f in plugins/.claude-plugin/marketplace.json plugins/brain/bin/brain plugins/brain/hooks/hooks.json plugins/brain/agy/hooks.json plugins/brain/skills/brain-ask/SKILL.md plugins/brain/workflows/nightly-ingest.md docs/tasks/plan-brain-hybrid-search.md docs/tasks/archive/2026-12-brain-rust.md docs/tasks/archive/2026-12-brain-inbox-sql.md systemd/llama-embed.service systemd/llama-server.service systemd/brain-api.service README.md .gitignore; do test -f "$f" || exit 1; done && test -x install.sh && test -x plugins/brain/bin/brain && ! grep -rn --exclude=import_projects.rs 'src/dotfiles' plugins crates/brain/src crates/brain/install.sh crates/brain/parity systemd install.sh && tar tzf /home/dobraga/.local/share/brain/backup/dotfiles-brain-20261219.tar.gz | grep -q 'plugins/brain/bin/brain' && cargo test --locked --manifest-path crates/brain/Cargo.toml
V2: cd /home/dobraga/src/brain && test "$(readlink -f /home/dobraga/.local/share/brain/brain-rs)" = /home/dobraga/src/brain/crates/brain/target/release/brain && test "$(readlink /home/dobraga/.local/bin/brain)" = /home/dobraga/src/brain/plugins/brain/bin/brain && test "$(readlink /home/dobraga/.gemini/config/plugins/brain)" = /home/dobraga/src/brain/plugins/brain/agy && python3 -I -c "import json,sys;d=json.load(open('/home/dobraga/.claude/plugins/known_marketplaces.json'))['brain-local'];sys.exit(0 if d['source']['path']==d['installLocation']=='/home/dobraga/src/brain/plugins' else 1)" && python3 -I -c "import json,sys;d=json.load(open('/home/dobraga/src/dotfiles/.claude/settings.json'))['extraKnownMarketplaces']['brain-local'];sys.exit(0 if d['source']['path']=='/home/dobraga/src/brain/plugins' else 1)" && ! grep -q 'src/dotfiles/plugins' /home/dobraga/.config/herdr-app/data/tasks/tasks.json && test "$(grep -o '/home/dobraga/src/brain/plugins/brain/' /home/dobraga/.config/herdr-app/data/tasks/tasks.json | wc -l)" -eq 9 && test ! -e /home/dobraga/src/dotfiles/crates/brain && test ! -e /home/dobraga/src/dotfiles/plugins && test ! -e /home/dobraga/src/dotfiles/docs/tasks/plan-brain-hybrid-search.md && test -x scripts/repoint.sh && /home/dobraga/.local/bin/claude plugin validate plugins && printf '{"cwd":"/tmp"}' | /home/dobraga/.local/bin/brain hook claude session-start >/dev/null && cargo test --locked --manifest-path crates/brain/Cargo.toml && O=$(sh crates/brain/parity/oracle.sh) && BRAIN_ORACLE="$O" uv run --project "$O" --locked python -I crates/brain/parity/bench.py --gate
V3: cd /home/dobraga/src/brain && cargo test --locked --manifest-path crates/brain/Cargo.toml && for t in batches_group_by_project_and_cap_size batches_skip_decided_files mark_writes_real_sha256 mark_rejects_path_outside_imports mark_rejects_sha_mismatch_with_import_manifest run_leaves_unmarked_files_pending run_respects_max_batches run_stops_on_lint_error run_child_env_disables_capture dry_run_writes_nothing status_json_counts; do grep -q "fn $t()" crates/brain/src/imports.rs || exit 1; done && for t in lint_errors_on_secret_in_knowledge_page lint_errors_on_redaction_marker_in_knowledge_page lint_errors_on_health_path_in_knowledge_page lint_ignores_secrets_in_raw; do grep -q "fn $t()" crates/brain/src/lint.rs || exit 1; done && grep -q 'brain consolidate imports mark' plugins/brain/workflows/import-consolidate.md && cargo build --release --locked --manifest-path crates/brain/Cargo.toml && /home/dobraga/.local/bin/brain lint && /home/dobraga/.local/bin/brain consolidate imports run --dry-run --max-batches 1 >/dev/null && O=$(sh crates/brain/parity/oracle.sh) && BRAIN_ORACLE="$O" uv run --project "$O" --locked python -I crates/brain/parity/bench.py --gate
V4: git -C /home/dobraga/Documents/obsidian_vault/vault check-ignore -q 'publish/5 - Brain/raw/imports/claude-mem/x/2026-W01.md' && W="/home/dobraga/Documents/obsidian_vault/vault/publish/5 - Brain" && /home/dobraga/.local/bin/brain consolidate imports status --json | python3 -I -c "import json,sys;d=json.load(sys.stdin);sys.exit(0 if d['batches_done']>=2 and d['decided']>=1 and d['files']==270 else 1)" && /home/dobraga/.local/bin/brain lint && ! grep -rlE 'Personal/Health|\[REDACTED:' "$W/concepts" "$W/entities" "$W/comparisons" "$W/queries" "$W/me.md" "$W/index.md"
V5: W="/home/dobraga/Documents/obsidian_vault/vault/publish/5 - Brain" && /home/dobraga/.local/bin/brain consolidate imports status --json | python3 -I -c "import json,sys;d=json.load(sys.stdin);sys.exit(0 if d['files']==270 and d['pending']==0 and d['decided']==270 and d['promoted']>=1 else 1)" && /home/dobraga/.local/bin/brain lint && ! grep -rlE 'Personal/Health|\[REDACTED:' "$W/concepts" "$W/entities" "$W/comparisons" "$W/queries" "$W/me.md" "$W/index.md" && test /home/dobraga/.local/state/brain/embeddings.db -nt "$W/_meta/ingestion/claude-mem-consolidation.json" && systemctl --user is-active --quiet llama-server.service && systemctl --user is-active --quiet brain-api.service && test ! -e /home/dobraga/.local/state/brain/consolidate.lock.imports-running
V6: cd /home/dobraga/src/brain && python3 -I crates/brain/parity/retrieval_eval.py --validate && python3 -I -c "import json,sys;d=json.load(open('crates/brain/parity/retrieval_eval.json'));sys.exit(0 if len(d)>=24 and sum(o['lang']=='pt' for o in d)==sum(o['lang']=='en' for o in d) else 1)" && systemctl --user is-active --quiet llama-embed.service && out=$(python3 -I crates/brain/parity/retrieval_eval.py --brain /home/dobraga/.local/bin/brain || true) && printf '%s\n' "$out" | tail -n 1 | grep -qxE 'PASS|FAIL'
V7: cd /home/dobraga/src/brain && cargo test --locked --manifest-path crates/brain/Cargo.toml && for t in setup_creates_scaffold_in_empty_vault setup_twice_is_byte_identical_with_user_edits setup_dry_run_writes_nothing setup_reports_template_diff_without_applying setup_never_overwrites_config setup_existing_schedule_id_left_untouched setup_existing_unit_left_untouched; do grep -q "fn $t()" crates/brain/tests/setup.rs || exit 1; done && cargo build --release --locked --manifest-path crates/brain/Cargo.toml && T=$(mktemp -d) && cp -a "/home/dobraga/Documents/obsidian_vault/vault/publish/5 - Brain" "$T/v" && (cd "$T/v" && find . -type f -exec sha256sum {} + | sort) > "$T/before" && /home/dobraga/.local/bin/brain setup --vault "$T/v" > "$T/out" && (cd "$T/v" && find . -type f -exec sha256sum {} + | sort) > "$T/after" && cmp "$T/before" "$T/after" && grep -qx 'created: 0' "$T/out" && /home/dobraga/.local/bin/brain setup --all --dry-run > "$T/real" && grep -qx 'created: 0' "$T/real" && rm -rf "$T" && O=$(sh crates/brain/parity/oracle.sh) && BRAIN_ORACLE="$O" uv run --project "$O" --locked python -I crates/brain/parity/bench.py --gate
```

## Approach (spec)
Order: move first, then consolidate, then setup. Moving is mechanical and proven by the existing gates; the consolidation then adds its new code once, in its final home, and the setup command ships from the new repo.

- **Order move → consolidate → setup**, not consolidate first: the consolidation adds Rust code; done first, that code would have to be committed in dotfiles before the history split or be lost from history. The system works identically after the move (gated), so consolidation loses nothing.
- **History kept** by rewriting a clone down to the crate and the brain plans (crate paths unchanged); the plugin was never committed, so it starts in the import commit.
- **Same layout** (`crates/brain`, `plugins/brain`) in the new repo: the crate embeds a plugin file by relative path and the benchmarks find the launcher the same way.
- **Consolidation runs in Rust** (`brain consolidate imports`), reusing the maintainer runner: batches of import notes per project, one headless Claude run per batch, every note marked promoted, skipped or blocked with its real hash. Alternative (feed imports through the inbox) rejected: archiving would duplicate 20 MB of raw notes.
- **Import is not re-runnable:** the brain's own hooks already capture every session since 2026-12-18, so a second importer would duplicate them. The frozen archive stays as a documented recovery path.
- **Notes not worth keeping stay in raw** (immutable, local, git-ignored), recorded as skipped with a reason; nothing is deleted.
- **Privacy is a lint rule:** a knowledge page holding a secret pattern, a redaction marker or the Health path fails `brain lint`, so the weekly lint keeps enforcing it.
- **Setup creates only what is missing**, reports `exists, left untouched` otherwise, shows template differences as a diff on request, never applies them. Vault location moves to the config file so a second vault works.
- **weekly-recap and update-resume stay in dotfiles**: they are general skills, find `brain` on the PATH.

## Decisions
1. **Order B → A → C** (move, consolidate, setup). A adds Rust code (Decision 5); with A first that code is uncommitted in DF and filter-repo (which reads commits) would drop it, or DF would need a brain commit the person did not ask for. B changes no behaviour and V2 proves the system works from NR before A starts. C last because its templates copy the consolidated wiki's `AGENTS.md`/`SCHEMA.md` and its zero-change proof (V7) must run on the final vault.
2. **NR layout mirrors DF:** `crates/brain/`, `plugins/.claude-plugin/marketplace.json`, `plugins/brain/`, `docs/tasks/{plan-brain-hybrid-search.md,archive/2026-12-brain-*.md}`, plus new `systemd/`, `scripts/`, root `install.sh`, `README.md`, `.gitignore`. Reason: `consolidate.rs:38` `include_str!("../../../plugins/brain/workflows/nightly-ingest.md")`, `bench.py:33-35` (`REPO = CRATE.parent.parent`, launcher `REPO/plugins/brain/bin/brain`) and `parity.py:54` resolve by relative path; plan-brain-hybrid-search checks use the same relative paths. No Cargo workspace (DF has none).
3. **History via filter-repo on a clone (T1):** `git clone --no-local /home/dobraga/src/dotfiles <tmp>`, then in it `uvx --from git-filter-repo==2.47.0 git-filter-repo --force --path crates/brain --path docs/tasks/archive/2026-12-brain-rust.md --path docs/tasks/archive/2026-12-brain-inbox-sql.md`, `git remote remove origin || true`, then T1 first checks NR holds only `.git`, `git -C NR log` reports no commits and `git -C NR remote` is empty, then `rm -rf NR/.git && rmdir NR`; if NR holds anything else it stops and reports. Then `mv <tmp> /home/dobraga/src/brain`. Keeps the 3 `feat(brain)` commits `e94aec7`, `282a736`, `e4932d7` (`git log --oneline -- crates/brain`, 2026-12-19) under unchanged paths. filter-repo is not installed (`git filter-repo` absent, 2026-12-19); the `uvx` pin is [UNVERIFIED], checked by T1 running it; Fallback if filter-repo fails: in a clone of DF run `git subtree split --prefix=crates/brain -b brain-split`, then in a fresh repo at the tmp path `git pull <clone> brain-split`; archived plans and the plugin are then added in the import commit. V1's `feat(brain)` commit count is then ≥1 and the fallback is recorded under `## As built`. Then copy the untracked P, `plugins/.claude-plugin/`, `docs/tasks/plan-brain-hybrid-search.md`, the 3 unit files from `~/.config/systemd/user/` (they already use `%h`), and commit once: `chore: import brain from dotfiles`.
4. **Repoint by one idempotent script** `NR/scripts/repoint.sh <root>`: relinks brain-rs (via `<root>/crates/brain/install.sh`, which rebuilds), installed brain, agy link; rewrites `brain-local` `source.path`/`installLocation` in `known_marketplaces.json` and DF `.claude/settings.json` (python3 stdlib JSON, temp file + rename, `.bak` copy first); replaces the path prefix `/home/dobraga/src/dotfiles/plugins/brain` with `<root>/plugins/brain` in the Herdr tasks file (9 occurrences, `grep -o … | wc -l`, 2026-12-19) after `herdr-tasks pause` of the three brain tasks, then `herdr-tasks resume`. No `claude plugin marketplace remove/add`: removing may uninstall the plugin; hooks run from the plugin cache `…/brain-local/brain/0.4.0` whose launcher only needs brain-rs, so plugin version stays 0.4.0 (plan-brain-hybrid-search V4 compares that cache). After repoint run `claude plugin marketplace update brain-local`. Rollback = Decision 14.
5. **`brain consolidate imports`** (new module `imports.rs`, routed from `consolidate::main`): `plan`, `run [--max-batches N] [--batch-kb 300] [--dry-run]`, `mark <path> --decision promoted|skipped|blocked [--pages a,b] --reason "<text>"`, `status [--json]`. Batches: undecided imports grouped by project slug, projects in ascending total size, files sorted by path (weeks in order), packed to ≤ 300 KB (≈ 20 MB / 300 KB ≈ 67 batches; size from `du -sb raw/imports` 19383561 B, plan-brain-hybrid-search Context, 2026-12-19; 300 KB [ACK], tuned by the T4 pilot); a single note over the cap is its own batch. `run` takes `consolidate.lock` per batch (so hook-triggered consolidation never overlaps), reuses `agent_cmd` (`claude -p`, `--permission-mode acceptEdits`, `--add-dir BRAIN_DIR`, model from `[ingest] claude_model`, 30 min timeout) with allowed tools `Read,Edit,Write,Glob,Grep,Bash(brain consolidate imports mark:*),Bash(brain lint:*)`, prompt = `import-consolidate.md` contract + batch paths; after each batch runs `brain lint` in-process and stops the run on any error (exit 1, batch notes left unmarked); files the maintainer did not mark stay pending for the next run. `mark` refuses a path outside `raw/imports/claude-mem/` and a file whose sha256 differs from the import manifest, then writes the entry. `status --json` keys: `files, decided, promoted, skipped, blocked, pending, batches_done`. Batch id = `b001`, `b002`, ... in plan order. `plan` prints one line per batch: `<id> <project> <files> <kb>`. `batches[].status` is one of `pending`, `running`, `done`, `failed`; `batches_done` counts `done`. The child runs with env `BRAIN_NO_CAPTURE=1` and `BRAIN_CONSOLIDATE=0` (listed in `main.rs:45`) and its prompt starts with `<!-- brain:maintainer -->` (as the Herdr prompts), so the ~67 maintainer sessions neither write inbox stubs nor start background consolidations. `run` with no pending file (also `--dry-run`) prints `nothing to do` and exits 0. While `run` is active it holds `BRAIN_STATE/consolidate.lock.imports-running` (removed on exit, checked by V5). The `consolidate.lock.imports-running` marker exists because the per-batch lock is released between batches, and a nightly consolidate could otherwise start in that gap.
6. **Consolidation manifest** `_meta/ingestion/claude-mem-consolidation.json`: `{"version":1,"files":{"<rel path>":{"sha256","decision","pages":[],"reason","batch","decided"}},"batches":[{"id","started","finished","files","status"}]}`. Not a sidecar (sidecars are for inbox notes, `SCHEMA.md:117-133`); imports stay where they are (`SCHEMA.md:114` raw is immutable).
7. **Contract `import-consolidate.md`** (maintainer prompt), on top of `AGENTS.md`/`SCHEMA.md`: read the batch notes in order; promote decisions with reasons, results with numbers and units, recurring problems and fixes, project goal/status/next steps, reusable tool lessons; skip trivial sessions, observer chatter, duplicates of existing pages, notes with no decision or result (reason required); block a note holding credentials, payment amounts, bank/account data, health or contact data (filename-only log entry, never the values). Project notes update `entities/<slug>.md` (required sections, `status: uncertain` unless the notes say otherwise, `SCHEMA.md:73-76`); cross-project topics go to `concepts/`; `sources:` cite the import paths; `coverage_start/end` from the notes; append one `## [YYYY-MM-DD] import | claude-mem <batch id>` entry to `log.md`; keep `index.md` counts right; never copy `[REDACTED:…]` markers; personal-area projects follow Open question 1's default. "Everything" = all 270 imports, which already hold every session summary and every decision/feature/bugfix observation of the snapshot; the 22151 `discovery`, 8966 `change` and 1732 `refactor` observations (`select type,count(*) from observations`, 2026-12-19) are per-tool-call notes the original export left out on purpose and stay out.
8. **Privacy lint rule (T3):** on knowledge pages and `index.md` only (not `AGENTS.md`, `SCHEMA.md`, `log.md`: `AGENTS.md` names the Health path in its own exclusion rule, 1 match by `grep -c`, 2026-12-19; the 2 knowledge pages, `index.md`, `me.md`, `SCHEMA.md`, `log.md` have 0), `redact::redact_detailed(text)` count > 0 → error `secret-like value`; literal `[REDACTED:` → error `redaction marker`; `Personal/Health` (from `config::SENSITIVE_GLOBS`) → error `sensitive path`. Raw notes untouched (warnings rule of `SCHEMA.md:55`). The live wiki lints `0 error(s), 0 warning(s)` today (`brain lint`, 2026-12-19).
9. **Resources during A:** T5 stops `llama-server.service` and `brain-api.service` (the 2B chat model; only one heavy server at a time; 2314 MB available, 4224 MB swap used, `free -m` 2026-12-19), pauses the three Herdr brain tasks, runs `brain consolidate imports run` under `systemd-run --user --unit brain-imports` (survives the worker), polls `status --json`, then `brain index` (llama-embed stays up for this), resumes tasks, restarts both units. The maintainer is a cloud chat model; embeddings stay local.
10. **Import stays one-shot:** `capture.rs` hooks have captured Claude and agy sessions natively since 2026-12-18 (inbox sidecars `_meta/ingestion/2026-12-18-2347…`), and claude-mem's 184 summaries after the snapshot date (`created_at > '2026-12-18'`, 2026-12-19) are the same sessions. Recovery path, documented in NR `README.md` (T1): extract the frozen archive to an empty dir, `BRAIN_DIR=<tmp> python3 -I -c 'import sys; sys.path.insert(0, "<dir>/plugins/brain"); from brain import cm_export; sys.exit(cm_export.main(["--db", "<fresh sqlite backup>"]))'`, copy only files absent from the vault (it refuses differing files by design).
11. **`brain setup` (T7, `setup.rs`):** scopes `--vault <dir>` (default `config::brain_dir()`), `--systemd`, `--schedules`, `--plugin`, `--all`; default = vault scaffold + state/config dirs + config.toml. Creates only missing items: dirs `concepts entities comparisons queries raw/{inbox,notes,self-reports,imports} _meta/ingestion` (with `.gitkeep` only in a dir it creates), seed files, managed templates, `~/.config/brain/config.toml` from the embedded `config.example.toml`, units into `~/.config/systemd/user/` (never enables; prints the `systemctl --user enable --now` line), Herdr tasks merged by id into the tasks file (temp + rename, `.bak`), plugin registration (`claude plugin marketplace add NR/plugins` + `claude plugin install brain@brain-local` only when `brain-local` is absent; agy link and installed brain link only when absent). Existing item → `exists, left untouched: <path>`; managed template that differs → `differs from template: <path>` and with `--show-diff` a `diff -u` output; never written. `--dry-run` prints the same plan and writes nothing. Last lines `created: <n>` and `differs: <n>`. Repo root = `current_exe()` resolved (`NR/crates/brain/target/release/brain`), five `.parent()` calls up, giving `NR`, or `--repo`. Templates are embedded with `include_str!` (`AGENTS.md`/`SCHEMA.md` copied verbatim from BRAIN_DIR after T5; `me.md`/`index.md`/`log.md` empty skeletons; `herdr-tasks.json` = the three brain tasks from the Herdr tasks file with `@REPO@` for the root). `me.md`, `index.md`, `log.md` skeletons are the minimum frontmatter plus heading that `brain lint` accepts with 0 errors (T7 tests this on a fresh vault). `--show-diff` prints `diff -u <existing> <template>` per differing managed file. The `herdr-tasks` pause/resume syntax is taken from `herdr-tasks --help` by the worker and recorded under `## As built`. `repoint.sh` is the one-off migration of existing DF-era links and is also the rollback tool (Decision 14); it stays in NR under `scripts/`. `setup --plugin` and `--schedules` only create what is absent for a new machine and never call or replace `repoint.sh`.
12. **Vault path in config:** `brain_dir()` = env `BRAIN_DIR` > `[paths] brain_dir` in config.toml > `DEFAULT_BRAIN_DIR`; setup writes `[paths]` only into a config it creates. Hooks then parse config.toml; the speed gate (V7) proves the cost.
13. **Skills:** `skills/weekly-recap` and `skills/update-resume` stay in DF (this plan does not touch how they are installed; their uncommitted edits stay untouched); they call `brain` on PATH (installed brain, repointed in T2) and require the plugin skill `brain-ask`.
14. **Rollback (B):** before any change T1 writes the tarball `~/.local/share/brain/backup/dotfiles-brain-20261219.tar.gz` (`crates/brain` without `target/`, `plugins/`, `docs/tasks/plan-brain-hybrid-search.md`). Rollback: `git -C /home/dobraga/src/dotfiles checkout -- crates/brain docs/tasks/archive/2026-12-brain-rust.md docs/tasks/archive/2026-12-brain-inbox-sql.md`, `tar xzf <tarball> -C /home/dobraga/src/dotfiles`, `sh /home/dobraga/src/brain/scripts/repoint.sh /home/dobraga/src/dotfiles` (copy the script out first if NR is removed), then `rm -rf /home/dobraga/src/brain`. The `.bak` copies of the three JSON files restore them byte-for-byte.

## Alternatives considered
- **A first (consolidate in DF, then move):** its new code would need a DF commit before filter-repo or would lose history; no gain since B keeps behaviour.
- **Feed imports through the inbox DB and the nightly workflow:** `brain inbox archive` writes each note to `raw/YYYY/MM/` (`ops.rs:1066`), duplicating 20 MB of raw that already exists, and the nightly prompt has no batching.
- **Session subagents consolidate directly:** ~5 M tokens of notes do not fit a worker's context budget; no resumable record.
- **Re-runnable Rust importer with a row cursor:** duplicates native capture for every session after 2026-12-18; more code for no new evidence.
- **Delete skipped notes:** breaks `SCHEMA.md:114` (raw immutable) and loses the source for a later re-judgment.
- **Plain `git subtree split`:** moves the crate to the repo root, breaking the relative paths of Decision 2; kept only as fallback with `subtree add --prefix`.
- **Move weekly-recap/update-resume into the plugin:** renames the skills (`brain:…`) and hides them from agents that read DF skills.
- **Setup as a shell script:** the person wants Rust where possible; the Rust tests prove idempotency directly.
- **`similar` crate for diffs:** a new dependency in a binary whose RSS is gated; `diff -u` is already on the machine.

## Non-goals
Pushing NR anywhere; committing the vault's wiki pages (the person decides); changing plan-brain (vault) or the hybrid ranking; uninstalling claude-mem; moving this plan to NR (it closes in DF).

## Risks (spec)
- **Hook latency from config parsing (Decision 12):** measured by the speed gate in V7; if it fails, T7 caches nothing new and instead reads `[paths]` only outside hooks (hooks keep env/default), recorded in As built.
- **Herdr rewrites its tasks file** while repoint/setup edits it: pause first, re-check V2's count after a Herdr restart (Manual).
- **Maintainer quality drift over ~67 runs:** pilot review (Manual) before T5; lint stops the run on any error; every note keeps a recorded decision for a later re-run of skipped ones.
- **Vault origin URL embeds a credential** (seen in `git remote -v`, 2026-12-19): out of scope here, flagged to the person; it is why committed pages must stay clean.
- **Gap** between the snapshot (2026-12-18 19:01) and the first hook capture: accepted.

## Context
- `crates/brain/src/main.rs:24-36` COMMANDS table (11 commands, no setup); `:68-79` dispatch.
- `crates/brain/src/config.rs:10` `DEFAULT_BRAIN_DIR`; `:11` `SENSITIVE_GLOBS = ["**/1 - Areas/Personal/Health/**"]`; `:51-57` `brain_dir`; `:182-194` config path; `:224` missing config → defaults.
- `crates/brain/src/consolidate.rs:33` 30 min timeout; `:38` contract `include_str!`; `:262-272` `claude -p` argv and allowed tools; `:333` lock; `:381` `main`.
- `crates/brain/src/redact.rs:185` `redact_detailed`, `:207` `redact`; `crates/brain/src/lint.rs:617` `lint`, `:740` `main`, no privacy check today.
- `crates/brain/parity/bench.py:33-38` paths and thresholds; `retrieval_eval.py:38` (exactly 12), `:72` (6 pt / 6 en), `:74` (≥ 6 non-lexical), `:149-152` PASS/FAIL, exit 0/1.
- `crates/brain/install.sh:1-11` build, brain-rs link, config copy once; `plugins/brain/bin/brain:3-7` launcher.
- Frozen `cm_export.py` (archive): summaries + `decision/feature/bugfix` titles grouped per project/ISO week, refuses differing files, stdlib only, `BRAIN_DIR` env.
- claude-mem DB 573 MB: 43811 observations, 13070 session summaries, 2026-03-27 → 2026-12-19 (read-only `sqlite3` via python, 2026-12-19). Import manifest: 270 files, 12995 sessions, coverage to 2026-12-18.
- Wiki today: 2 knowledge pages (`concepts/work-activity.md`, `entities/obsidian-vault.md`), `raw/imports` 20 MB (`du -sh`, 2026-12-19).
- Explorers 2 and 5 did not reply; their facts (redaction, install paths) were read directly by the planner. No consultant: strong planner.

## Task detail
- **T1:** Decision 14 tarball first. Decision 3 clone, filter, move. Copy untracked files (Decision 2), unit files to `systemd/`. Edit the 3 path strings (Scope). Root `install.sh` = `exec "$(dirname "$0")/crates/brain/install.sh" "$@"`. `README.md`: layout, install, rollback (Decision 14), import recovery (Decision 10). `.gitignore`: `target/`, `.venv/`, `__pycache__/`. Commit. Do not touch links or DF.
- **T2:** Write `scripts/repoint.sh` (Decision 4), run it with NR, run V2's gates; only when they pass delete the DF paths (Scope Delete). On any failure: rollback (Decision 14) and stop.
- **T3:** Decisions 5-8. Tests named in V3 use temp dirs and a fake agent via `run_with`-style injection.
- **T4:** Add `publish/5 - Brain/raw/imports/` to the vault `.gitignore`. `brain consolidate imports run --max-batches 2` (run orders projects by total size ascending, so the pilot covers the smallest ones). Report the pages written.
- **T5:** Decision 9, after the Manual pilot approval. Poll until `pending` is 0 or a run exits 1; on exit 1 fix nothing, report the lint output.
- **T6:** Write 24 queries (12 pt, 12 en, ≥ 12 non-lexical) whose `relevant` paths are knowledge pages created or updated in T4-T5, chosen by reading pages, never by running search. Change `retrieval_eval.py:38` to `len(data) < 24`, `:72` to equal pt/en counts, `:74` to `non_lex < len(data) // 2`. Record the verdict line in As built.
- **T7:** Decisions 11-12; README section. `setup_twice_is_byte_identical_with_user_edits`: run setup on a temp vault + temp HOME, edit `AGENTS.md`, `me.md`, `config.toml`, a unit file, run again, compare a sha256 map of every file; assert `exists, left untouched` lines and `created: 0`.

## Test cases
- T1: V1; edge: filter-repo fallback path recorded if used.
- T2: V2; edge: `repoint.sh` run twice changes nothing (second run prints no change).
- T3: V3 test ids; edge cases: oversized note, sha mismatch, path traversal (`../`), unmarked files, child env, nothing pending exits 0.
- T4: V4; edge: a lint error stops the pilot.
- T5: V5; edge: resumed run skips decided files.
- T6: V6; edge: `--validate` rejects 23 queries.
- T7: V7 test ids; edge: dry-run on empty vault, differing unit, existing Herdr id.

## Manual steps
- After T4: read the pilot pages and `log.md`; approve or edit `import-consolidate.md`, then T5.
- After T2: new Claude and agy sessions show the briefing; a stub appears in `brain inbox list`.
- After T2: restart Herdr; the three brain tasks show NR paths; the next nightly run succeeds.

## Todo
- [ ] T1 new repo (V1)
- [ ] T2 repoint and clean (V2)
- [ ] T3 import command and lint rule (V3)
- [ ] T4 pilot (V4)
- [ ] T5 full consolidation (V5)
- [ ] T6 gold set and eval (V6)
- [ ] T7 setup (V7)
- [ ] Manual: pilot approved
- [ ] Manual: live sessions capture
- [ ] Manual: Herdr tasks repointed

## As built
- Gate: none outside this plan. Z2 (pilot approval) given in chat; Z3 applied: `[paths] brain_dir` deferred, V7 trimmed accordingly (no brain_dir config tests).
- T1: filter-repo used (uvx pin `git-filter-repo==2.47.0` verified); NR import commit 815e1fe; 3 feat(brain) commits kept. NR pre-existed as an empty `.git`, replaced per Decision 3 guard.
- T2: `scripts/repoint.sh`; backups are `.bak-repoint` (not `.bak`: an unrelated `tasks.json.bak` existed); the settings backup was moved to `~/.local/share/brain/backup/dotfiles-settings.json.bak-repoint`. The 3 Herdr brain tasks were already paused before T2 and stay paused. Herdr syntax: `herdr-tasks pause|resume <id> | --all`.
- T3: batch count at 300 KB was 141 (not ~67). Run used `--batch-kb 600`. Extra: `--project` filter (37a91ff) and canonical project names `_meta/import-projects.json` (83a54dd, 91 entries; `herdr-app` kept separate from `dotfiles`).
- T4: first pilot (2 smallest projects) skipped both notes; second pilot (herdr-app, mlops-platform) promoted 3 notes into 2 entity pages, approved by the person.
- T5: ingest model set to `haiku` in `~/.config/brain/config.toml`. Final: 270 decided, 167 promoted, 56 skipped, 47 blocked, lint 0 errors, privacy grep clean, `brain index` 4m42s (341 pages, 53 docs / 644 chunks embedded). Not verified: fidelity of the generated pages against the raw notes.
- T6: 24-query gold set: BM25 hit@5 17/24 MRR@10 0.610 median 534 ms; hybrid hit@5 22/24 MRR@10 0.741 median 625 ms; verdict PASS. This resolves the inconclusive eval of plan-brain-hybrid-search.
- T7: `brain setup` (011d172), 7 setup tests, zero changes on a copy of the real vault; hook RSS peak 8120 KB of 8192 KB (thin margin).
- V1 grep now excludes `import_projects.rs` (T3 unit-test fixtures contain `src/dotfiles` as data, not an install path).
- Manual steps (live Claude/agy session capture, Herdr tasks repointed after restart) not run.
Planner: opus/high, tokens n/a, explorers 6, follow-ups 0, consult 0, plan-review 1/8/5 (round 2 not run)

## Baseline
```text
e4932d7569142e0655eeb0cd241cc401ffd06097
 M .claude/settings.json
 M .zshrc
 M docs/tasks/lessons.md
 M skills/update-resume/SKILL.md
 M skills/weekly-recap/SKILL.md
?? .claude/hooks/notify.log.2026-12-05
?? .claude/hooks/perm-probe.py
?? docs/tasks/plan-brain-hybrid-search.md
?? docs/tasks/plan-brain-repo-setup.md
?? docs/tasks/plan-planner-benchmark-hard.md
?? docs/tasks/plan-planner-benchmark-hard.spec.md
?? docs/tasks/plan-planner-benchmark.md
?? docs/tasks/plan-planner-benchmark.spec.md
?? plugins/.claude-plugin/marketplace.json
?? plugins/brain/.claude-plugin/plugin.json
?? plugins/brain/.gitignore
?? plugins/brain/agy/hooks.json
?? plugins/brain/agy/plugin.json
?? plugins/brain/bin/brain
?? plugins/brain/hooks/hooks.json
?? plugins/brain/skills/brain-ask/SKILL.md
?? plugins/brain/workflows/daily-notes.md
?? plugins/brain/workflows/nightly-ingest.md
?? plugins/brain/workflows/weekly-lint.md
?? skills/.agent-usage.json
?? tests/test_planner_bench.py
```
