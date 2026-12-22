#!/usr/bin/env python3
"""Plan-tasks routing, plan parsing, task slicing, and delegation helper CLI.

Manages v2 per-harness routing profiles at ~/.config/plan-tasks/routing.json,
parses Task Tables and slices per-task worker prompts deterministically, and
delegates external slots to herdr_delegate.py.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any


def _load_herdr_delegate() -> Any:
    if "herdr_delegate" in sys.modules:
        return sys.modules["herdr_delegate"]
    script_path = (
        Path(__file__).resolve().parents[2]
        / "herdr-delegate"
        / "scripts"
        / "herdr_delegate.py"
    )
    spec = importlib.util.spec_from_file_location("herdr_delegate", script_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"unable to load herdr_delegate from {script_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["herdr_delegate"] = module
    spec.loader.exec_module(module)
    return module


hd = _load_herdr_delegate()

DEFAULT_CONFIG_PATH = Path.home() / ".config" / "plan-tasks" / "routing.json"
CONFIG_VERSION = hd.CONFIG_VERSION
VALID_TIERS = ("cheap", "mid", "strong", "xstrong")
VALID_ROLES = hd.VALID_ROLES
VERIFY_BLOCK_RE = re.compile(r"^```verify\n(.*?)^```", re.MULTILINE | re.DOTALL)
CHECK_LINE_RE = re.compile(r"^(V\d+):\s*(.+)$")
SPEC_H1_RE = re.compile(r"^# Spec\b", re.MULTILINE)
TABLE_HEADER_RE = re.compile(r"^\|\s*task\s*\|", re.IGNORECASE)
TASK_ID_RE = re.compile(r"^(T\d+)\b")
V_ID_RE = re.compile(r"\bV(\d+)(?:-V(\d+))?\b")
DECISION_START_RE = re.compile(r"^(?:#{3,4} |[-*] )?(?:\*\*)?(?:D(\d+)\b|(\d+)[.)]\s)", re.MULTILINE)
DECISION_CITE_RE = re.compile(
    r"\bDecisions?\s+(D?\d+(?:(?:\s*,\s*(?:and\s+)?|\s+(?:and|to|through)\s+|\s*[-–&/]\s*)D?\d+)*)",
    re.IGNORECASE,
)
CONTEXT_MAX_LINES = 60
OTHER_CHECK_MAX_CHARS = 200


def resolve_config_path(cli_config: str | None = None) -> Path:
    """Resolve routing config path from CLI flag, env var, or default."""
    if cli_config:
        return Path(cli_config).expanduser()
    env_cfg = os.environ.get("PLAN_TASKS_ROUTING")
    if env_cfg:
        return Path(env_cfg).expanduser()
    return DEFAULT_CONFIG_PATH


def validate_profile(profile: Any, *, harness: str | None = None) -> dict[str, Any]:
    """Validate and normalize a single harness routing profile."""
    if not isinstance(profile, dict):
        raise ValueError("routing profile must be a JSON object")
    planner = hd._validate_slot(profile.get("planner"), "planner", harness=harness)
    raw_workers = profile.get("workers")
    if not isinstance(raw_workers, dict) or not raw_workers:
        raise ValueError("workers must be a non-empty object keyed by tier")
    workers: dict[str, dict[str, Any]] = {}
    for tier, slot in raw_workers.items():
        if tier not in VALID_TIERS:
            raise ValueError(f"workers tier must be one of {VALID_TIERS}, got {tier!r}")
        workers[tier] = hd._validate_slot(slot, f"workers.{tier}", harness=harness)
    out: dict[str, Any] = {"planner": planner, "workers": workers}
    if profile.get("explorer") is not None:
        out["explorer"] = hd._validate_slot(profile["explorer"], "explorer", harness=harness)
    return out


def load_routing_store(config_path: Path) -> dict[str, Any]:
    """Load v2 routing store, returning an empty store when missing or invalid."""
    return hd.load_v2_store(config_path, version=CONFIG_VERSION)


def load_routing(config_path: Path, harness: str) -> dict[str, Any] | None:
    """Load the saved routing profile for a specific harness."""
    return hd.load_v2_profile(config_path, harness, version=CONFIG_VERSION)


def save_routing(profile: dict[str, Any], config_path: Path, harness: str) -> Path:
    """Validate and atomically save one harness's routing profile in the v2 store."""
    normalized = validate_profile(profile, harness=harness)
    return hd.save_v2_profile(
        config_path,
        harness,
        normalized,
        tmp_prefix=".routing-",
        version=CONFIG_VERSION,
    )


def analyze_delegation(profile: dict[str, Any] | None) -> tuple[bool, list[str]]:
    """Determine whether a profile needs herdr-delegate and which slots are external."""
    if not profile:
        return False, []
    external: list[str] = []
    planner = profile.get("planner")
    if isinstance(planner, dict) and planner.get("agent") != "current":
        external.append("planner")
    explorer = profile.get("explorer")
    if isinstance(explorer, dict) and explorer.get("agent") != "current":
        external.append("explorer")
    workers = profile.get("workers") or {}
    if isinstance(workers, dict):
        for tier in sorted(workers.keys()):
            slot = workers[tier]
            if isinstance(slot, dict) and slot.get("agent") != "current":
                external.append(f"workers.{tier}")
    return bool(external), external


def profile_warnings(profile: dict[str, Any] | None) -> list[str]:
    """Return non-fatal configuration warnings (e.g. duplicate worker tiers)."""
    if not isinstance(profile, dict):
        return []
    warnings: list[str] = []
    workers = profile.get("workers") or {}
    if isinstance(workers, dict):
        by_target: dict[tuple[str | None, str | None, str | None, str | None], list[str]] = {}
        for tier in sorted(workers.keys()):
            slot = workers[tier]
            if isinstance(slot, dict) and slot.get("agent") == "opencode":
                key = (slot.get("agent"), slot.get("model"), slot.get("effort"), slot.get("on"))
                by_target.setdefault(key, []).append(tier)
        for (_agent, model, effort, _on), tiers in by_target.items():
            if len(tiers) >= 2:
                target_desc = f"{model}#{effort}" if effort and model and "#" not in model else model
                warnings.append(
                    f"workers {', '.join(tiers)} all target opencode/{target_desc!r} and will run identical commands"
                )
    return warnings


def discover_env(
    config_path: Path, harness: str | None = None, *, include_models: bool | None = None
) -> dict[str, Any]:
    """Discover caller harness, installed CLIs/models, hc state, and routing profile."""
    current_harness = hd.detect_harness(harness, hd.find_binary("hc"))
    store = load_routing_store(config_path)
    profile = store["profiles"].get(current_harness)
    if not isinstance(profile, dict):
        profile = None
    needs_delegate, external_slots = analyze_delegation(profile)

    probe_models = (profile is None) if include_models is None else bool(include_models)
    caps = hd.discover_capabilities(harness=current_harness, include_models=probe_models)

    return {
        "config_path": str(config_path),
        "current_harness": current_harness,
        "all_harnesses": sorted(store["profiles"].keys()),
        "saved_routing": profile,
        "models_probed": caps["models_probed"],
        "needs_delegate": needs_delegate,
        "external_slots": external_slots,
        "hc_available": caps["hc_available"],
        "hc_path": caps["hc_path"],
        "hc_terminal_id": caps["hc_terminal_id"],
        "hc_templates": caps["hc_templates"],
        "hc_machines": caps["hc_machines"],
        "agents": caps["agents"],
    }


def _strip_cell(val: str) -> str:
    """Trim a table cell, unwrapping backticks only when they enclose all of it."""
    text = val.strip()
    m = re.fullmatch(r"`([^`]*)`", text)
    return m.group(1).strip() if m else text


def _split_list(val: str) -> list[str]:
    text = val.strip()
    if not text or text in ("-", "—", "none", "None"):
        return []
    return [_strip_cell(p) for p in text.split(",") if _strip_cell(p)]


def _expand_checks(val: str) -> list[str]:
    out: list[str] = []
    for m in V_ID_RE.finditer(val):
        start = int(m.group(1))
        end = int(m.group(2)) if m.group(2) else start
        for n in range(start, end + 1):
            vid = f"V{n}"
            if vid not in out:
                out.append(vid)
    return out


def _group_key(val: str) -> int | str:
    cleaned = _strip_cell(val)
    return int(cleaned) if cleaned.isdigit() else cleaned


def parse_plan(plan_path: Path) -> dict[str, Any]:
    """Extract checks, Task Table rows, parallel groups, and verify task from a plan."""
    if not plan_path.is_file():
        raise FileNotFoundError(f"plan file not found: {plan_path}")

    legacy_spec = plan_path.with_suffix(".spec.md")
    source_path = legacy_spec if legacy_spec.is_file() else plan_path
    text = source_path.read_text(encoding="utf-8")

    if legacy_spec.is_file():
        text = text + "\n" + plan_path.read_text(encoding="utf-8")
    else:
        m_spec = SPEC_H1_RE.search(text)
        if m_spec:
            text = text[m_spec.start() :]

    checks: dict[str, str] = {}
    m_verify = VERIFY_BLOCK_RE.search(text)
    if m_verify:
        for line in m_verify.group(1).splitlines():
            m_chk = CHECK_LINE_RE.match(line.strip())
            if m_chk:
                checks[m_chk.group(1)] = m_chk.group(2).strip()

    lines = text.splitlines()
    table_start = next(
        (idx for idx, ln in enumerate(lines) if TABLE_HEADER_RE.match(ln)), None
    )
    rows: list[dict[str, Any]] = []
    if table_start is not None:
        for ln in lines[table_start + 1 :]:
            stripped = ln.strip()
            if not stripped.startswith("|"):
                break
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if not cells or all(set(c) <= set("-: ") for c in cells):
                continue
            if len(cells) < 7:
                continue
            task_text = _strip_cell(cells[0])
            effort = _strip_cell(cells[1]).lower()
            tier = _strip_cell(cells[2]).lower()
            owns = _split_list(cells[3])
            depends_on = _split_list(cells[4])
            group = _group_key(cells[5])
            row_checks = _expand_checks(cells[6])
            m_id = TASK_ID_RE.match(task_text)
            task_id = m_id.group(1) if m_id else f"T{len(rows) + 1}"
            is_verify = "verify_plan.py" in cells[6] or task_text.lower().startswith(
                f"{task_id.lower()} verify and close"
            )
            rows.append(
                {
                    "id": task_id,
                    "task": task_text,
                    "effort": effort,
                    "tier": tier,
                    "owns": owns,
                    "depends_on": depends_on,
                    "group": group,
                    "checks": row_checks,
                    "is_verify": is_verify,
                }
            )

    groups_by_key: dict[int | str, list[dict[str, Any]]] = {}
    verify_task: dict[str, Any] | None = None
    for row in rows:
        if row["is_verify"]:
            verify_task = row
            continue
        groups_by_key.setdefault(row["group"], []).append(row)

    groups = [{"group": g, "tasks": t} for g, t in groups_by_key.items()]
    return {
        "plan": str(plan_path),
        "spec_source": str(source_path),
        "checks": checks,
        "groups": groups,
        "verify_task": verify_task,
    }


def _extract_h2(text: str, heading: str) -> str:
    m = re.search(
        rf"^## {re.escape(heading)}(?:[ \t]*\([^\n]*\))?\s*\n(.*?)(?=^## |\Z)",
        text,
        re.MULTILINE | re.DOTALL | re.IGNORECASE,
    )
    return m.group(1).strip() if m else ""


def _split_h3_blocks(body: str) -> list[tuple[str, str]]:
    if not body:
        return []
    matches = list(re.finditer(r"^### (.+)$", body, re.MULTILINE))
    if not matches:
        return []
    blocks: list[tuple[str, str]] = []
    for idx, m in enumerate(matches):
        start = m.start()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(body)
        blocks.append((m.group(1).strip(), body[start:end].strip()))
    return blocks


def _owned_paths(owns: list[str]) -> list[str]:
    paths: list[str] = []
    for entry in owns:
        cleaned = re.sub(r"^(?:Create|Modify|Delete)\s+", "", entry.strip()).strip("`")
        if cleaned:
            paths.append(cleaned)
    return paths


def _cited_decisions(text: str) -> list[int]:
    """Return the Decision numbers a text cites: `Decisions 1 to 9, 15 and 16`, `D3`."""
    cited = {int(n) for n in re.findall(r"\bD(\d+)\b", text)}
    for m in DECISION_CITE_RE.finditer(text):
        for part in re.finditer(r"(\d+)(?:\s*(?:to|through|[-–])\s*D?(\d+))?", m.group(1)):
            start = int(part.group(1))
            cited.update(range(start, int(part.group(2) or start) + 1))
    return sorted(cited)


def _split_decisions(body: str) -> dict[int, str]:
    """Split a Decisions section into unindented numbered items, nested lines included."""
    matches = list(DECISION_START_RE.finditer(body))
    out: dict[int, str] = {}
    for idx, m in enumerate(matches):
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(body)
        out.setdefault(int(m.group(1) or m.group(2)), body[m.start() : end].strip())
    return out


def _decisions_section(body: str, cited: list[int], source: Path) -> tuple[str, list[str]]:
    """Render the cited Decisions in full and the others as a title index."""
    if not body:
        return "", [f"task cites Decisions {cited} but the plan has none"] if cited else []
    items = _split_decisions(body)
    if not items:
        return body, []
    missing = [n for n in cited if n not in items]
    warnings = [f"cited Decision {n} not found in {source}" for n in missing]
    parts = [items[n] for n in cited if n in items]
    parts.extend(f"WARNING: {w}. Report it before relying on it." for w in warnings)
    others = [n for n in items if n not in cited]
    if others:
        titles = []
        for n in others:
            m = re.search(r"\*\*(.+?)\*\*", items[n])
            title = re.sub(r"^D?\d+[.:)]?\s*", "", m.group(1)).rstrip(".:") if m else ""
            titles.append(f"{n} {title}".strip())
        parts.append(
            f"Not cited by this task (full text in {source}, `## Decisions`; "
            f"read one only if you need it): {'; '.join(titles)}."
        )
    return "\n".join(parts), warnings


def _other_checks(checks: dict[str, str], own: list[str], source: Path) -> list[str]:
    """Render the plan's checks that other tasks own, long commands cut."""
    others = {vid: cmd for vid, cmd in checks.items() if vid not in own}
    if not others:
        return []
    lines = [
        "",
        "## Other tasks' checks (your change must not break them)",
        (
            "Run each one your files can affect. One that fails only because its own task has not "
            f"run yet is fine; fix any other failure you cause, or report it. Full text in {source}."
        ),
    ]
    for vid, cmd in others.items():
        cut = len(cmd) > OTHER_CHECK_MAX_CHARS
        lines.append(f"- {vid}: {cmd[:OTHER_CHECK_MAX_CHARS]}{' ... (cut)' if cut else ''}")
    return lines


def _context_units(body: str) -> list[str]:
    """Split Context into `###` blocks, or into unindented lines with their nested lines."""
    pattern = r"^(?=### )" if re.search(r"^### ", body, re.MULTILINE) else r"^(?=\S)"
    return [u.rstrip() for u in re.split(pattern, body, flags=re.MULTILINE) if u.strip()]


def slice_task(
    plan_path: Path,
    task_id: str,
    *,
    name: str | None = None,
    reply_file: str | None = None,
    parent_hc_id: str | None = None,
    native: bool = False,
    rules: list[str] | None = None,
) -> dict[str, Any]:
    """Deterministically slice a single task brief from a plan/spec (0 LLM tokens).

    `native` targets an in-process subagent: no reply file and no `hc send`.
    `rules` are extra lines for the Boundaries section.
    """
    parsed = parse_plan(plan_path)
    target_id = task_id.strip().upper()
    row: dict[str, Any] | None = None
    for grp in parsed["groups"]:
        for candidate in grp["tasks"]:
            if candidate["id"].upper() == target_id:
                row = candidate
                break
        if row:
            break
    if row is None and parsed["verify_task"] and parsed["verify_task"]["id"].upper() == target_id:
        row = parsed["verify_task"]
    if row is None:
        raise ValueError(f"task {target_id!r} not found in {parsed['spec_source']}")

    source_path = Path(parsed["spec_source"])
    spec_text = source_path.read_text(encoding="utf-8")
    if source_path == plan_path:
        m_spec = SPEC_H1_RE.search(spec_text)
        if m_spec:
            spec_text = spec_text[m_spec.start() :]

    id_pat = re.compile(rf"\b{re.escape(target_id)}\b")
    owned = _owned_paths(row["owns"])

    # Task detail
    detail_body = _extract_h2(spec_text, "Task detail")
    task_detail = ""
    for heading, block in _split_h3_blocks(detail_body):
        if id_pat.search(heading):
            task_detail = block
            break
    if not task_detail and detail_body:
        matched_lines = [ln for ln in detail_body.splitlines() if id_pat.search(ln)]
        if matched_lines:
            task_detail = "\n".join(matched_lines)
        elif len(detail_body.splitlines()) <= 40:
            task_detail = detail_body

    # Tests
    tests_body = _extract_h2(spec_text, "Tests")
    task_tests = ""
    for heading, block in _split_h3_blocks(tests_body):
        if id_pat.search(heading):
            task_tests = block
            break
    if not task_tests and tests_body:
        matched_lines = [ln for ln in tests_body.splitlines() if id_pat.search(ln)]
        if matched_lines:
            task_tests = "\n".join(matched_lines)
        elif len(tests_body.splitlines()) <= 30:
            task_tests = tests_body

    # Target text
    target_body = _extract_h2(spec_text, "Target text")
    target_blocks: list[str] = []
    h3_targets = _split_h3_blocks(target_body)
    if h3_targets:
        for heading, block in h3_targets:
            label = heading.split(":", 1)[0].strip()
            label_match = (
                bool(label)
                and len(label) >= 2
                and re.fullmatch(r"[A-Za-z0-9_-]+", label) is not None
                and re.search(rf"\b{re.escape(label)}\b", task_detail) is not None
            )
            path_match = any(p in heading or Path(p).name in heading for p in owned)
            if label_match or path_match:
                target_blocks.append(block)
    elif target_body and any(p in target_body for p in owned):
        target_blocks.append(target_body)

    # Scope and Decisions (a legacy plan may keep them outside the spec file)
    plan_text = plan_path.read_text(encoding="utf-8")
    scope_body = _extract_h2(spec_text, "Scope") or _extract_h2(plan_text, "Scope")
    decisions_source = source_path
    decisions_body = _extract_h2(spec_text, "Decisions")
    if not decisions_body:
        decisions_source = plan_path
        decisions_body = _extract_h2(plan_text, "Decisions")
    cited = _cited_decisions("\n".join([row["task"], task_detail, task_tests, *target_blocks]))
    decisions_section, warnings = _decisions_section(decisions_body, cited, decisions_source)

    # Context: all of it, minus evidence items (`E<n>`) that belong to other tasks
    evidence_tags = set(re.findall(r"\bE\d+\b", task_detail))
    context_lines: list[str] = []
    for unit in _context_units(_extract_h2(spec_text, "Context")):
        m_tag = re.match(r"(?:### |[-*] )?(?:\*\*)?(E\d+)\b", unit)
        if m_tag and m_tag.group(1) not in evidence_tags and not any(p in unit for p in owned):
            continue
        context_lines.extend(unit.splitlines())
    truncated_ctx = len(context_lines) > CONTEXT_MAX_LINES
    context_lines = context_lines[:CONTEXT_MAX_LINES]

    checks_lines = [
        f"- {vid}: {parsed['checks'][vid]}"
        for vid in row["checks"]
        if vid in parsed["checks"]
    ]

    stem = plan_path.stem
    if stem.startswith("plan-"):
        stem = stem[len("plan-") :]
    worker_name = (
        hd._sanitize_hc_name(name) if name else hd._sanitize_hc_name(stem, target_id.lower())
    )
    reply_path = reply_file or str(
        Path(tempfile.gettempdir()) / "herdr-delegate" / f"{worker_name}.md"
    )

    owns_section = (
        "\n".join(f"- {item}" for item in row["owns"])
        if row["owns"]
        else "Read-only: edit nothing"
    )
    ctx_section = (
        "\n".join(context_lines) if context_lines else f"See {source_path} (`## Context`)."
    )
    if truncated_ctx:
        ctx_section += f"\n(Truncated to {CONTEXT_MAX_LINES} lines; full context in {source_path}.)"
    checks_section = "\n".join(checks_lines) if checks_lines else "None"

    role = "the worker" if native else "a delegated worker in Herdr"
    parts = [
        f"You are {role} (`{worker_name}`). Complete only the task below, tests included.",
        f"It is cut from the approved plan {source_path}; open that only for something missing here.",
        "",
        "## Task",
        f"- **Row:** {row['task']} (tier: `{row['tier']}`, effort: `{row['effort']}`)",
    ]
    if task_detail:
        parts.extend(["", task_detail])
    parts.extend(["", "## Owns (files you may create/edit/delete)", owns_section])
    if scope_body:
        parts.extend(
            ["", "## Scope (the whole plan's; Owns above limits what you edit)", scope_body]
        )
    if decisions_section:
        parts.extend(["", "## Decisions", decisions_section])
    parts.extend(["", "## Context", ctx_section])
    if target_blocks:
        parts.extend(["", "## Target text", "\n\n".join(target_blocks)])
    if task_tests:
        parts.extend(["", "## Tests", task_tests])
    parts.extend(
        [
            "",
            "## Checks (run last, must exit 0)",
            checks_section,
            *_other_checks(parsed["checks"], row["checks"], source_path),
            "",
            "## Boundaries",
            "- Never start subagents or `hc` child terminals.",
            "- Never edit files outside Owns.",
            "- Never commit, stash or push.",
            "- Never grade your own work against a rubric assigned to another judge.",
            *(f"- {rule}" for rule in rules or []),
            "- If a Decision proves wrong or impossible, or you are blocked by missing context, ambiguity, or a permission prompt, stop and report `blocked: <reason>`.",
            "",
            "## Reply",
        ]
    )
    report = "a concise summary (changed files, exact check commands + exit status and closing output, any deviation or doubt, or `blocked: <reason>`)"
    if native:
        parts.append(f"Return {report} as your final message. Claim nothing you did not run.")
    else:
        parts.extend([f"Write {report} to:", f"`Reply file: {reply_path}`"])
    if parent_hc_id and not native:
        parts.extend(
            [
                "",
                "When done or blocked, also notify your parent terminal:",
                f'`hc send {parent_hc_id} "Done ({worker_name}): <one-line summary>; details in {reply_path}"`',
                f'(or `"Blocked ({worker_name}): <reason>"`).',
            ]
        )

    return {
        "plan": str(plan_path),
        "spec_source": str(source_path),
        "task_id": row["id"],
        "tier": row["tier"],
        "effort": row["effort"],
        "owns": row["owns"],
        "checks": row["checks"],
        "name": worker_name,
        "reply_file": None if native else reply_path,
        "warnings": warnings,
        "prompt": "\n".join(parts) + "\n",
    }


def cmd_discover(args: argparse.Namespace) -> int:
    cfg = resolve_config_path(args.config)
    include_models: bool | None = None
    if args.with_models:
        include_models = True
    elif args.no_models:
        include_models = False
    try:
        info = discover_env(cfg, harness=args.harness, include_models=include_models)
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(info, indent=2))
    return 0


def cmd_save_routing(args: argparse.Namespace) -> int:
    cfg = resolve_config_path(args.config)
    raw = sys.stdin.read() if args.json_input == "-" else args.json_input
    try:
        harness = hd.detect_harness(args.harness, hd.find_binary("hc"))
        data = json.loads(raw)
        normalized = validate_profile(data, harness=harness)
        named_slots: list[tuple[str, dict[str, Any]]] = [("planner", normalized["planner"])]
        if "explorer" in normalized:
            named_slots.append(("explorer", normalized["explorer"]))
        for tier, slot in sorted(normalized["workers"].items()):
            named_slots.append((f"workers.{tier}", slot))
        hd.validate_slots_capabilities(named_slots, harness=harness)
        saved_path = save_routing(normalized, cfg, harness=harness)
    except (json.JSONDecodeError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    saved_profile = load_routing(saved_path, harness)
    needs_delegate, external_slots = analyze_delegation(saved_profile)
    print(
        json.dumps(
            {
                "saved": str(saved_path),
                "harness": harness,
                "routing": saved_profile,
                "needs_delegate": needs_delegate,
                "external_slots": external_slots,
                "warnings": profile_warnings(saved_profile),
            },
            indent=2,
        )
    )
    return 0


def cmd_parse_plan(args: argparse.Namespace) -> int:
    try:
        parsed = parse_plan(Path(args.plan))
    except FileNotFoundError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(parsed, indent=2))
    return 0


def cmd_slice_task(args: argparse.Namespace) -> int:
    try:
        sliced = slice_task(
            Path(args.plan),
            args.task_id,
            name=args.name,
            reply_file=args.reply_file,
            parent_hc_id=args.parent_hc_id,
            native=args.native,
            rules=args.rule,
        )
        if args.out:
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(sliced.pop("prompt"), encoding="utf-8")
            sliced["prompt_file"] = str(out_path)
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(sliced, indent=2))
    return 0


def cmd_launch(args: argparse.Namespace) -> int:
    cfg = resolve_config_path(args.config)
    try:
        harness = hd.detect_harness(args.harness, hd.find_binary("hc"))
        routing = load_routing(cfg, harness)
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    if not routing:
        print(
            json.dumps(
                {
                    "error": f"no routing profile for harness {harness!r} at {cfg}; run save-routing"
                }
            ),
            file=sys.stderr,
        )
        return 2

    slot: dict[str, Any] | None = None
    slot_label = args.tier or args.role
    if args.tier:
        slot = routing.get("workers", {}).get(args.tier)
        if not slot:
            print(
                json.dumps(
                    {
                        "error": f"tier {args.tier!r} is not configured for harness {harness!r} in {cfg}"
                    }
                ),
                file=sys.stderr,
            )
            return 2
    elif args.role == "explorer":
        slot = routing.get("explorer") or routing.get("workers", {}).get("cheap")
        if not slot:
            print(
                json.dumps(
                    {
                        "error": f"neither 'explorer' nor 'workers.cheap' is configured for harness {harness!r} in {cfg}"
                    }
                ),
                file=sys.stderr,
            )
            return 2
    elif args.role == "planner":
        slot = routing.get("planner")
        if not slot:
            print(
                json.dumps(
                    {"error": f"'planner' is not configured for harness {harness!r} in {cfg}"}
                ),
                file=sys.stderr,
            )
            return 2
    else:
        print(
            json.dumps({"error": "specify --tier or --role explorer/planner"}),
            file=sys.stderr,
        )
        return 2

    if slot.get("agent") == "current":
        print(
            json.dumps(
                {
                    "error": (
                        f"slot {slot_label!r} uses 'current' and must run as a native subagent, "
                        "not via herdr-delegate"
                    )
                }
            ),
            file=sys.stderr,
        )
        return 2

    hd_argv = [
        "--harness",
        harness,
        "launch",
        "--name",
        args.name,
        "--cwd",
        args.cwd,
        "--role",
        args.role,
        "--agent",
        slot["agent"],
    ]
    if args.tier:
        hd_argv.extend(["--tier", args.tier])
    if slot.get("model"):
        hd_argv.extend(["--model", slot["model"]])
    if slot.get("effort"):
        hd_argv.extend(["--effort", slot["effort"]])
    if slot.get("on"):
        hd_argv.extend(["--on", slot["on"]])
    if slot["agent"] == "custom":
        hd_argv.extend(["--custom-cmd", json.dumps(slot["cmd"])])
    if args.read_only or args.role == "explorer":
        hd_argv.append("--read-only")
    if args.task_id is not None:
        hd_argv.extend(["--task-id", args.task_id])
    if args.prompt is not None:
        hd_argv.extend(["--prompt", args.prompt])
    if args.prompt_file is not None:
        hd_argv.extend(["--prompt-file", args.prompt_file])
    if args.reply_file is not None:
        hd_argv.extend(["--reply-file", args.reply_file])
    if args.no_parent:
        hd_argv.append("--no-parent")
    if args.no_inline_prompt:
        hd_argv.append("--no-inline-prompt")
    if args.wait_ready_timeout is not None:
        hd_argv.extend(["--wait-ready-timeout", str(args.wait_ready_timeout)])
    if args.dry_run:
        hd_argv.append("--dry-run")

    return int(hd.main(hd_argv))


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser for plan_tasks."""
    parser = argparse.ArgumentParser(description="Plan-tasks routing, slicing, and launch helper")
    parser.add_argument("--config", help="Override routing.json path")
    parser.add_argument(
        "--harness",
        help="Override caller harness profile name (agy|claude|opencode|codex|default)",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_disc = sub.add_parser("discover", help="Discover caller harness, installed agents/models, hc and routing")
    disc_grp = p_disc.add_mutually_exclusive_group()
    disc_grp.add_argument("--with-models", action="store_true", help="Probe live model/effort/template/machine lists")
    disc_grp.add_argument("--no-models", action="store_true", help="Skip live model/effort/template/machine probes")
    p_disc.set_defaults(func=cmd_discover)

    p_save = sub.add_parser("save-routing", help="Validate and save routing profile for the active harness")
    p_save.add_argument("json_input", help="JSON string or '-' for stdin")
    p_save.set_defaults(func=cmd_save_routing)

    p_parse = sub.add_parser("parse-plan", help="Parse Task Table and verify block from a plan")
    p_parse.add_argument("plan", help="Path to docs/tasks/plan-<slug>.md")
    p_parse.set_defaults(func=cmd_parse_plan)

    p_slice = sub.add_parser("slice-task", help="Build a deterministic task prompt slice from a plan/spec")
    p_slice.add_argument("plan", help="Path to docs/tasks/plan-<slug>.md")
    p_slice.add_argument("task_id", help="Task ID (e.g. T1)")
    p_slice.add_argument("--name", help="Override worker terminal name")
    p_slice.add_argument("--out", help="Write rendered prompt to this file (and leave it out of the JSON)")
    p_slice.add_argument("--native", action="store_true", help="Prompt for a native subagent: no reply file, no hc send")
    p_slice.add_argument("--rule", action="append", default=[], help="Extra Boundaries line (repeatable)")
    p_slice.add_argument("--reply-file", help="Override reply file path in prompt")
    p_slice.add_argument(
        "--parent-hc-id",
        default=os.environ.get("HC_TERMINAL_ID") or None,
        help="Parent hc terminal ID for completion notification",
    )
    p_slice.set_defaults(func=cmd_slice_task)

    p_launch = sub.add_parser("launch", help="Launch a routed plan-tasks worker/explorer/planner via herdr_delegate")
    p_launch.add_argument("--name", required=True, help="Unique hc terminal name")
    p_launch.add_argument("--cwd", default=".", help="Working directory")
    p_launch.add_argument("--role", default="worker", choices=VALID_ROLES, help="Role: worker|explorer|planner")
    p_launch.add_argument("--tier", choices=VALID_TIERS, help="Worker tier to resolve from routing.json")
    p_launch.add_argument("--read-only", action="store_true", help="Launch agent in read-only/plan mode")
    p_launch.add_argument("--task-id", help="Optional task ID label (e.g. T1)")
    p_launch.add_argument("--prompt", help="Initial prompt text")
    p_launch.add_argument("--prompt-file", help="Path to file containing initial prompt")
    p_launch.add_argument("--reply-file", help="Path for worker's structured reply")
    p_launch.add_argument("--no-parent", action="store_true", help="Pass --no-parent to hc run")
    p_launch.add_argument("--no-inline-prompt", action="store_true", help="Wait for readiness then send prompt via hc send")
    p_launch.add_argument("--wait-ready-timeout", type=int, default=30, help="Readiness timeout in seconds")
    p_launch.add_argument("--dry-run", action="store_true", help="Print planned command without launching")
    p_launch.set_defaults(func=cmd_launch)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
