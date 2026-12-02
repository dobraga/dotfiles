# Plan: HCL/Terraform syntax highlighting in gpui-kit (upstream PR)

## Scope
- **Goal (approved: "vamos fazer o 1"):** contribute HCL syntax highlighting to the tree-sitter highlighter of [longbridge/gpui-kit](https://github.com/longbridge/gpui-kit) (Apache-2.0). It covers Terraform (`.tf`, `.tfvars`) through aliases. The PR follows CONTRIBUTING.md: one PR that does one thing, a small diff, no unrelated refactors, and a `## Public API` section grouped by crate.
- **Why:** the Herdr desktop app uses gpui-kit's `Editor`/`EditorState`. Its `.language()` only resolves built-in grammars, so `.tf` files open uncoloured while `.py` files are coloured.
- **Honest limit:** merging this PR does **not** change the installed Herdr. Herdr has to bump gpui-kit to a release that contains this PR, and enable `tree-sitter-hcl` or `tree-sitter-languages`. That is a separate follow-up: the issue text is drafted here but not filed. The `dg-file-view` mod (`~/src/herdr-mods`) is out of scope.
- **Repo / branch:** a new working clone at `~/src/gpui-kit`, branch `feat/hcl-language`, created from the upstream default branch (`main`). Paths in the Task Table are relative to `~/src/gpui-kit` unless they are absolute.
- **Touched outside the clone:**
  - `~/.cache/gpui-kit-hcl/` holds the probe crate and the draft texts.
  - In dotfiles, only this plan file is touched; the orchestrator updates its Findings and Todo.
  - `/tmp/gk-src` is never touched. It is a read-only planning clone and may vanish.
- **Gated (STOP, needs the user's explicit OK):** local commit, `gh repo fork`, push, PR, and the Herdr issue. Nothing external is touched before the STOP.

## Diagrams
```mermaid
flowchart LR
  T0 --> T1
  T1 --> T2
  T1 --> T3
  T2 --> T4
  T3 --> T4
  T4 --> T5
```

## Decisions
- Contribute HCL syntax highlighting to the tree-sitter highlighter of longbridge/gpui-kit as one upstream PR; Terraform (`.tf`, `.tfvars`) works through aliases (spec: Task detail)
- Working clone at `~/src/gpui-kit`, branch `feat/hcl-language`, created from the upstream default branch (`main`) (spec: Task detail)
- `tf`, `tfvars` and `terraform` aliases go in both `from_name` and `language_name.rs`, as every existing short alias does (spec: Task detail)
- The HCL query puts specific patterns first and the generic identifier last, because the first matching pattern wins (spec: Task detail)
- Merging this PR does not change the installed Herdr; the Herdr issue is drafted but not filed (spec: Follow-ups)
- The PR lists the new `Language` variant as a note under `## Public API`, not as `## Breaking Changes`; maintainers judge (spec: Assumptions)
- Local commit, `gh repo fork`, push, PR and the Herdr issue are gated and need the user's explicit OK; nothing external is touched before the STOP (spec: Todo)

## Task Table

| task | effort | model | owns | depends on | group |
|---|---|---|---|---|---|
| T0 Step 0: fresh clone, branch, probes P0-P5 (no edits) | low: fixed commands with fixed expected outputs; the only long step is a background `cargo check` | cheap | Create `~/src/gpui-kit/` (git clone, absolute path) | — | A |
| T1 Grammar wiring, HCL query and its tests | med: 6 files, but each edit copies the Lua/Kotlin pattern with exact text given below; the risk (ABI, query compile, precedence) is caught by tests | mid | Modify `crates/component/Cargo.toml`; Modify `crates/kit/Cargo.toml`; Modify `Cargo.lock`; Modify `crates/component/src/highlighter/languages.rs`; Create `crates/component/src/highlighter/languages/hcl/highlights.scm`; Modify `crates/component/src/highlighter/highlighter.rs` | T0 | B |
| T2 Alias table, diff detection, example fixture | low: three string-table edits and one fixture, exact text given; an existing test covers them | cheap | Modify `crates/component/src/highlighter/language_name.rs`; Modify `crates/component/src/diff/presentation.rs`; Create `examples/fixtures/test.tf` | T1 (serial: same cargo target dir, and T1 must compile first) | C |
| T3 Standalone probe (no gpui): grammar ABI + query + first-wins captures | low: a 2-file scratch crate given verbatim, one command | cheap | Create `~/.cache/gpui-kit-hcl/probe/Cargo.toml`; Create `~/.cache/gpui-kit-hcl/probe/src/main.rs` (its `Cargo.lock`/`target/` are generated) | T1 | C |
| T4 Draft PR description and Herdr issue (not filed) | low: prose from the outlines below plus evidence copied from Findings; wording matters for a public PR | mid | Create `~/.cache/gpui-kit-hcl/pr-description.md`; Create `~/.cache/gpui-kit-hcl/herdr-issue.md` | T1, T2, T3 | D |
| T5 Verify (read-only): run every command in Verification, send failures to the owning task | low | cheap | — (read-only) | T0-T4 | E |

## Alternatives considered
- **Use the `syntect` engine (it knows Terraform):** rejected. Herdr picks the engine and colours `.py` through tree-sitter; switching engines is Herdr's call and beyond our reach.
- **Register HCL at runtime** (`LanguageRegistry::register` in Herdr or a mod): rejected for now. Herdr is closed source and mods have no API for grammars, so it needs a Herdr change anyway (follow-up 3).
- **Use the Terraform dialect grammar:** rejected. The crate's Rust binding exposes only `LANGUAGE` (HCL); the dialect has no Rust binding.
- **Copy Zed's terraform-extension query:** rejected. It is an older copy (nvim `cb79d24`) of the same file; adapting the original keeps one pinned source.
- **Put aliases only in `from_name`:** rejected. Editing defaults, diff detection and syntect canonicalisation go through `language_name.rs`, and every existing alias lives in both (F2).
- **Skip diff detection and the fixture to shrink the diff:** rejected. The precedent PRs ship a fixture, every highlighted extension is in `detected_language`, and together they cost about 40 lines.

## Non-goals
- Herdr changes and the `dg-file-view` mod.
- Terraform-specific query refinements (nvim's `terraform/highlights.scm`: `var`/`local` builtins, type keywords), injections (heredoc), locals, folds and indents.
- The syntect backend.
- `gpui-base`.
- Website docs (no language list exists, F9) and `release-notes.md` (maintainer-written, F9).
- Any refactor or reformat of untouched code.

## Risks
- **Long first build and disk use:** mitigated by background runs and P5.
- **Upstream `main` moves before the PR:** rebase at the gate.
- **Maintainers may want a different query style, or no diff/fixture lines:** the changes are small and easy to drop on request.
- **Query quality is subjective:** the screenshot from the manual steps helps.
- **`tree-sitter-languages` grows:** the HCL parser is small, about 680 states.

## Rollback
- Nothing external is touched before the gate.
- To undo the work, run `rm -rf ~/src/gpui-kit ~/.cache/gpui-kit-hcl` after confirming nothing there is wanted. Dotfiles keeps only this plan.
- After the gate, if a step was later approved and run, close the PR (`gh pr close`), delete the fork branch (`git push fork --delete feat/hcl-language`) and optionally the fork.

Spec: [plan-gpui-kit-hcl.spec.md](plan-gpui-kit-hcl.spec.md)
