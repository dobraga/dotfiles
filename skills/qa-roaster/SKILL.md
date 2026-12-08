---
name: qa-roaster
description: >-
  Roast the code: ruthless QA and security review of software or infrastructure by one fresh read-only subagent, reporting bugs, security holes (OWASP: injection, auth, access control, secrets), edge cases and misconfigurations (Docker, Kubernetes, Terraform, CI/CD) by severity; fixes nothing. TRIGGER when the user asks to roast, QA or security-review code (a branch, a diff, an API, a service, a path) or infra files, e.g. "roast this branch", "roast the code in <path>", "QA my manifests"; never proactively after edits. Not for ML projects, notebooks, leakage or modeling (use ds-roast); not for a plain correctness review of a diff (use the built-in /code-review).
---

# QA roaster

A fresh reviewer with no conversation history reads the target and reports bugs, security holes and infra misconfigurations. It cannot edit files, so it only finds problems; the implementer fixes them.

## Inputs
- Target: default = the current branch diff against the merge-base with the default branch, plus uncommitted changes. Or the paths or PR the user names.
- Repo root: default `git rev-parse --show-toplevel`.
- Skill dir: the directory holding this SKILL.md (`~/.claude/skills/qa-roaster` or `~/.gemini/skills/qa-roaster`).

## 0. Guard
No subagent tool (Claude `Agent`, AGY `invoke_subagent`): print `qa-roaster not run: a same-context review is not a fresh review` and stop.

## 1. Launch
One reviewer: [agents/roaster.md](agents/roaster.md). Tier `mid`, effort `medium`. Claude Code: `subagent_type: "Explore"` (see Isolation), plus `model` and `effort` from the active harness's `workers.mid` in `~/.config/herdr-delegate/routing.json` (via `herdr_delegate.py discover`; default `sonnet` if unconfigured). AGY: `invoke_subagent`. Prompt, verbatim, nothing else added (no conversation, no author justification):

`You are a fresh, read-only QA reviewer with no conversation history; do not ask questions. Read <SKILL_DIR>/agents/roaster.md and follow it exactly. Target: <TARGET>. Repository root: <REPO_ROOT> (read and search it; read every changed file in full; never edit or write files, never run commands that change files). Return your report as your final message.`

## 2. Failed reviewer
An error, a timeout, or a reply with neither findings nor `NO FINDINGS` means the reviewer did not review: retry once, then report `qa-roaster not run`. Never report it as "no findings".

## 3. Output
Relay the report sorted by severity (CRITICAL first). Fix nothing unless the user asks.

## Scope
- ML methodology (leakage, evaluation flaws, modeling anti-patterns): `ds-roast`.
- A plain correctness review of a diff: the built-in `/code-review`.
- One lens only. Do not split into several reviewers.

## Isolation
Probed 2026-11-30 in Claude Code (headless), with a marker planted in the parent conversation and two child agents:
- Conversation: both `Explore` and `general-purpose` children were clean of conversation (the marker was not visible).
- Instructions: `general-purpose` received `~/.claude/CLAUDE.md` and `AGENTS.md`. `Explore` saw neither.
- Type chosen: `subagent_type: "Explore"`, because it is clean of conversation and instructions, has no Edit or Write tools, and read a 400-line file through to its last line.
- AGY `invoke_subagent` isolation and read-only behaviour: [UNVERIFIED], not probed.
