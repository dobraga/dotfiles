#!/usr/bin/env python3
"""Herdr cross-agent delegation helper CLI.

Discovers installed agents/models/machines, manages v2 per-harness routing
profiles, builds and runs interactive `hc` worker or read-only explorer
launches, and parses `plan-tasks` Task Tables.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

DEFAULT_CONFIG_PATH = Path.home() / ".config" / "herdr-delegate" / "routing.json"
CONFIG_VERSION = 2
VALID_AGENTS = ("current", "opencode", "claude", "agy", "codex", "custom")
VALID_TIERS = ("cheap", "mid", "strong", "xstrong")
VALID_EFFORTS = ("low", "medium", "high", "xhigh")
VALID_ROLES = ("worker", "explorer", "planner")
HARNESS_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
HC_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
FALLBACK_BIN_DIRS = (
    Path.home() / ".opencode" / "bin",
    Path.home() / ".local" / "bin",
    Path("/opt/homebrew/bin"),
    Path("/usr/local/bin"),
)
VERIFY_BLOCK_RE = re.compile(r"^```verify\n(.*?)^```", re.MULTILINE | re.DOTALL)
CHECK_LINE_RE = re.compile(r"^(V\d+):\s*(.+)$")
SPEC_H1_RE = re.compile(r"^# Spec\b", re.MULTILINE)
TABLE_HEADER_RE = re.compile(r"^\|\s*task\s*\|", re.IGNORECASE)
TASK_ID_RE = re.compile(r"^(T\d+)\b")
V_ID_RE = re.compile(r"\bV(\d+)(?:-V(\d+))?\b")


def resolve_config_path(cli_config: str | None = None) -> Path:
    """Resolve routing config path from CLI flag, env var, or default."""
    if cli_config:
        return Path(cli_config).expanduser()
    env_cfg = os.environ.get("HERDR_DELEGATE_CONFIG")
    if env_cfg:
        return Path(env_cfg).expanduser()
    return DEFAULT_CONFIG_PATH


def find_binary(name: str) -> str | None:
    """Locate an executable on PATH or standard fallback directories."""
    found = shutil.which(name)
    if found:
        return found
    for d in FALLBACK_BIN_DIRS:
        candidate = d / name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def _run_text(cmd: list[str], timeout: int = 10) -> tuple[int, str]:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        return res.returncode, res.stdout
    except (OSError, subprocess.SubprocessError):
        return 1, ""


def _normalize_harness(name: str) -> str:
    cleaned = name.strip().lower()
    if not HARNESS_NAME_RE.match(cleaned):
        raise ValueError(f"invalid harness name {name!r}: must match {HARNESS_NAME_RE.pattern}")
    return cleaned


def _harness_from_app(app_name: str | None) -> str | None:
    if not app_name:
        return None
    low = app_name.strip().lower()
    if low in ("antigravity", "agy"):
        return "agy"
    if low in ("claude", "claude-code"):
        return "claude"
    if low == "opencode":
        return "opencode"
    if low == "codex":
        return "codex"
    return None


def detect_harness(cli_harness: str | None = None, hc_bin: str | None = None) -> str:
    """Detect the active caller harness from override, env vars, or hc metadata."""
    if cli_harness and cli_harness.strip():
        return _normalize_harness(cli_harness)
    env_harness = os.environ.get("HERDR_HARNESS")
    if env_harness and env_harness.strip():
        return _normalize_harness(env_harness)

    keys = os.environ.keys()
    if any(k.startswith("ANTIGRAVITY_") for k in keys):
        return "agy"
    if "CLAUDECODE" in os.environ or any(k.startswith("CLAUDE_CODE_") for k in keys):
        return "claude"
    if "OPENCODE" in os.environ or any(k.startswith("OPENCODE_") for k in keys):
        return "opencode"
    if any(k.startswith("CODEX_") for k in keys):
        return "codex"

    term_id = os.environ.get("HC_TERMINAL_ID")
    hc = hc_bin or find_binary("hc")
    if term_id and hc:
        code, out = _run_text([hc, "get", term_id, "--json"], timeout=5)
        if code == 0 and out.strip():
            try:
                info = json.loads(out)
                if isinstance(info, dict):
                    app = (info.get("status") or {}).get("app") or (info.get("foreground") or {}).get("name")
                    mapped = _harness_from_app(app)
                    if mapped:
                        return mapped
            except json.JSONDecodeError:
                pass
    return "default"


def _validate_slot(slot: Any, label: str) -> dict[str, Any]:
    if not isinstance(slot, dict):
        raise ValueError(f"{label} must be an object")
    agent = slot.get("agent")
    if agent not in VALID_AGENTS:
        raise ValueError(f"{label}.agent must be one of {VALID_AGENTS}, got {agent!r}")
    out: dict[str, Any] = {"agent": agent}

    tier = slot.get("tier")
    if tier is not None:
        if tier not in VALID_TIERS:
            raise ValueError(f"{label}.tier must be one of {VALID_TIERS}, got {tier!r}")
        out["tier"] = tier

    model = slot.get("model")
    if model is not None:
        if not isinstance(model, str) or not model.strip():
            raise ValueError(f"{label}.model must be a non-empty string when provided")
        out["model"] = model.strip()
    if agent == "opencode" and not out.get("model"):
        raise ValueError(f"{label}.model is required when agent is 'opencode'")

    effort = slot.get("effort")
    if effort is not None:
        if effort not in VALID_EFFORTS:
            raise ValueError(f"{label}.effort must be one of {VALID_EFFORTS}, got {effort!r}")
        out["effort"] = effort

    cmd = slot.get("cmd")
    if agent == "custom":
        if not isinstance(cmd, list) or not cmd or not all(isinstance(s, str) and s.strip() for s in cmd):
            raise ValueError(f"{label}.cmd must be a non-empty list of strings when agent is 'custom'")
        out["cmd"] = [s.strip() for s in cmd]
    elif cmd is not None:
        raise ValueError(f"{label}.cmd is only valid when agent is 'custom'")

    on_machine = slot.get("on")
    if on_machine is not None:
        if not isinstance(on_machine, str) or not on_machine.strip():
            raise ValueError(f"{label}.on must be a non-empty string when provided")
        out["on"] = on_machine.strip()

    return out


def validate_profile(profile: Any) -> dict[str, Any]:
    """Validate and normalize a single harness routing profile."""
    if not isinstance(profile, dict):
        raise ValueError("routing profile must be a JSON object")
    planner = _validate_slot(profile.get("planner"), "planner")
    raw_workers = profile.get("workers")
    if not isinstance(raw_workers, dict) or not raw_workers:
        raise ValueError("workers must be a non-empty object keyed by tier")
    workers: dict[str, dict[str, Any]] = {}
    for tier, slot in raw_workers.items():
        if tier not in VALID_TIERS:
            raise ValueError(f"workers tier must be one of {VALID_TIERS}, got {tier!r}")
        workers[tier] = _validate_slot(slot, f"workers.{tier}")
    out: dict[str, Any] = {"planner": planner, "workers": workers}
    if profile.get("explorer") is not None:
        out["explorer"] = _validate_slot(profile["explorer"], "explorer")
    return out


def load_routing_store(config_path: Path) -> dict[str, Any]:
    """Load v2 routing store, returning an empty store when missing or invalid."""
    empty = {"version": CONFIG_VERSION, "profiles": {}}
    if not config_path.is_file():
        return empty
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty
    if (
        not isinstance(data, dict)
        or data.get("version") != CONFIG_VERSION
        or not isinstance(data.get("profiles"), dict)
    ):
        return empty
    return {"version": CONFIG_VERSION, "profiles": dict(data["profiles"])}


def load_routing(config_path: Path, harness: str) -> dict[str, Any] | None:
    """Load the saved routing profile for a specific harness."""
    profile = load_routing_store(config_path)["profiles"].get(harness)
    return profile if isinstance(profile, dict) else None


def save_routing(profile: dict[str, Any], config_path: Path, harness: str) -> Path:
    """Validate and atomically save one harness's routing profile in the v2 store."""
    norm_harness = _normalize_harness(harness)
    normalized = validate_profile(profile)
    store = load_routing_store(config_path)
    store["profiles"][norm_harness] = normalized

    config_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".routing-", suffix=".tmp", dir=str(config_path.parent)
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(store, fh, indent=2)
            fh.write("\n")
        os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, config_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return config_path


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


def _list_opencode_models(opencode_bin: str) -> list[str]:
    code, out = _run_text([opencode_bin, "models"], timeout=10)
    if code != 0:
        return []
    models: list[str] = []
    for line in out.splitlines():
        token = line.strip().split()[0] if line.strip() else ""
        if token and "/" in token:
            models.append(token)
    return models


def _list_agy_models(agy_bin: str) -> list[dict[str, str]]:
    code, out = _run_text([agy_bin, "models"], timeout=10)
    if code != 0:
        return []
    models: list[dict[str, str]] = []
    for line in out.splitlines():
        stripped = line.strip()
        if not stripped or stripped.lower().startswith("fetching"):
            continue
        if "\t" in stripped:
            mid, label = stripped.split("\t", 1)
            models.append({"id": mid.strip(), "label": label.strip()})
        else:
            token = stripped.split()[0]
            if "-" in token:
                models.append({"id": token, "label": token})
    return models


def _list_hc_templates(hc_bin: str) -> list[str]:
    code, out = _run_text([hc_bin, "templates", "--json"], timeout=5)
    if code != 0 or not out.strip():
        return []
    try:
        parsed = json.loads(out)
        items = parsed.get("templates", []) if isinstance(parsed, dict) else parsed
        if isinstance(items, list):
            return [str(t["name"]) for t in items if isinstance(t, dict) and t.get("name")]
    except json.JSONDecodeError:
        pass
    return [ln.strip().split()[0] for ln in out.splitlines() if ln.strip()]


def _list_hc_machines(hc_bin: str) -> list[Any]:
    code, out = _run_text([hc_bin, "machine", "ls", "--json"], timeout=5)
    if code != 0 or not out.strip():
        return []
    try:
        parsed = json.loads(out)
        if isinstance(parsed, list):
            return parsed
        if isinstance(parsed, dict) and isinstance(parsed.get("machines"), list):
            return parsed["machines"]
    except json.JSONDecodeError:
        pass
    return []


def discover_env(config_path: Path, harness: str | None = None) -> dict[str, Any]:
    """Discover caller harness, installed CLIs/models, hc state, and harness profile."""
    hc_bin = find_binary("hc")
    oc_bin = find_binary("opencode")
    claude_bin = find_binary("claude")
    agy_bin = find_binary("agy")
    codex_bin = find_binary("codex")

    current_harness = detect_harness(harness, hc_bin)
    store = load_routing_store(config_path)
    profile = store["profiles"].get(current_harness)
    if not isinstance(profile, dict):
        profile = None
    needs_delegate, external_slots = analyze_delegation(profile)

    return {
        "config_path": str(config_path),
        "current_harness": current_harness,
        "all_harnesses": sorted(store["profiles"].keys()),
        "saved_routing": profile,
        "needs_delegate": needs_delegate,
        "external_slots": external_slots,
        "hc_available": bool(hc_bin),
        "hc_path": hc_bin,
        "hc_terminal_id": os.environ.get("HC_TERMINAL_ID") or None,
        "hc_templates": _list_hc_templates(hc_bin) if hc_bin else [],
        "hc_machines": _list_hc_machines(hc_bin) if hc_bin else [],
        "agents": {
            "opencode": {
                "installed": bool(oc_bin),
                "path": oc_bin,
                "models": _list_opencode_models(oc_bin) if oc_bin else [],
            },
            "claude": {"installed": bool(claude_bin), "path": claude_bin},
            "agy": {
                "installed": bool(agy_bin),
                "path": agy_bin,
                "models": _list_agy_models(agy_bin) if agy_bin else [],
            },
            "codex": {"installed": bool(codex_bin), "path": codex_bin},
        },
    }


def build_agent_argv(
    agent: str,
    model: str | None = None,
    effort: str | None = None,
    agent_bin: str | None = None,
    prompt: str | None = None,
    read_only: bool = False,
    custom_cmd: list[str] | None = None,
) -> tuple[list[str], bool]:
    """Build interactive CLI argv for an external agent and report if prompt is inline."""
    if agent == "current" or agent not in VALID_AGENTS:
        raise ValueError(f"cannot build external argv for agent {agent!r}")

    if agent == "custom":
        if not custom_cmd or not all(isinstance(s, str) and s.strip() for s in custom_cmd):
            raise ValueError("custom agent requires a non-empty command list")
        return list(custom_cmd), False

    bin_path = agent_bin or find_binary(agent) or agent
    has_prompt = bool(prompt)

    if agent == "opencode":
        argv = [bin_path, "mini"]
        if model:
            argv.extend(["-m", model])
        if read_only:
            argv.extend(["--agent", "plan"])
        if prompt:
            argv.extend(["-p", prompt])
        return argv, has_prompt

    if agent == "claude":
        argv = [bin_path]
        if model:
            argv.extend(["--model", model])
        if effort:
            argv.extend(["--effort", effort])
        if read_only:
            argv.extend(["--tools", "Read,Grep,Glob"])
        if prompt:
            argv.append(prompt)
        return argv, has_prompt

    if agent == "codex":
        argv = [bin_path, "--no-daemon"]
        if model:
            argv.extend(["--model", model])
        if read_only:
            argv.extend(["--sandbox", "read-only"])
        if prompt:
            argv.append(prompt)
        return argv, has_prompt

    # agy
    argv = [bin_path]
    if model:
        argv.extend(["--model", model])
    argv.extend(["--mode", "plan" if read_only else "accept-edits"])
    if prompt:
        argv.extend(["-i", prompt])
    return argv, has_prompt


def build_hc_run_cmd(
    hc_bin: str,
    name: str,
    cwd: str,
    agent_argv: list[str],
    labels: dict[str, str] | None = None,
    on_machine: str | None = None,
    no_parent: bool = False,
) -> list[str]:
    """Build an `hc run --bg --json` command launching an interactive worker."""
    if not HC_NAME_RE.match(name):
        raise ValueError(
            f"invalid hc terminal name {name!r}: must be 1-32 chars of [a-z0-9_-], starting with [a-z0-9]"
        )
    cmd = [hc_bin, "run", "--bg", "--json", "--name", name, "--cwd", cwd]
    if on_machine:
        cmd.extend(["--on", on_machine])
    if no_parent:
        cmd.append("--no-parent")
    for k, v in (labels or {}).items():
        cmd.extend(["--label", f"{k}={v}"])
    cmd.append("--")
    cmd.extend(agent_argv)
    return cmd


def _strip_cell(val: str) -> str:
    return val.strip().strip("`")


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

    if source_path == plan_path:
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


def _read_prompt(args: argparse.Namespace) -> str | None:
    if args.prompt and args.prompt_file:
        raise ValueError("pass either --prompt or --prompt-file, not both")
    if args.prompt_file:
        return Path(args.prompt_file).read_text(encoding="utf-8")
    return args.prompt


def _parse_custom_cmd(raw: str | None) -> list[str] | None:
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"--custom-cmd must be a JSON array: {exc}") from exc
    if not isinstance(parsed, list) or not parsed or not all(isinstance(s, str) and s.strip() for s in parsed):
        raise ValueError("--custom-cmd must be a non-empty JSON array of strings")
    return [s.strip() for s in parsed]


def _resolve_target(
    args: argparse.Namespace, config_path: Path, harness: str
) -> dict[str, Any]:
    role = args.role
    tier = args.tier
    agent = args.agent
    model = args.model
    effort = args.effort
    on_machine = args.on
    custom_cmd = _parse_custom_cmd(args.custom_cmd)
    read_only = bool(args.read_only or role == "explorer")

    slot: dict[str, Any] | None = None
    if tier or (not agent and role in ("explorer", "planner")):
        routing = load_routing(config_path, harness)
        if not routing:
            raise ValueError(
                f"no routing profile for harness {harness!r} at {config_path}; run save-routing or pass --agent"
            )
        if tier:
            if tier not in VALID_TIERS:
                raise ValueError(f"--tier must be one of {VALID_TIERS}, got {tier!r}")
            slot = routing.get("workers", {}).get(tier)
            if not slot:
                raise ValueError(f"tier {tier!r} is not configured for harness {harness!r} in {config_path}")
        elif role == "explorer":
            slot = routing.get("explorer") or routing.get("workers", {}).get("cheap")
            if not slot:
                raise ValueError(
                    f"neither 'explorer' nor 'workers.cheap' is configured for harness {harness!r} in {config_path}"
                )
        elif role == "planner":
            slot = routing.get("planner")
            if not slot:
                raise ValueError(f"'planner' is not configured for harness {harness!r} in {config_path}")

    if slot:
        agent = agent or slot.get("agent")
        model = model or slot.get("model")
        effort = effort or slot.get("effort")
        custom_cmd = custom_cmd or slot.get("cmd")
        on_machine = on_machine or slot.get("on")

    if not agent:
        raise ValueError("specify --tier, --role explorer/planner (with saved routing), or --agent")
    return {
        "harness": harness,
        "role": role,
        "tier": tier,
        "agent": agent,
        "model": model,
        "effort": effort,
        "custom_cmd": custom_cmd,
        "on": on_machine,
        "read_only": read_only,
    }


def _run_json_cmd(cmd: list[str], timeout: int = 60) -> tuple[int, dict[str, Any] | None, str, str]:
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    parsed: dict[str, Any] | None = None
    if res.stdout.strip():
        try:
            obj = json.loads(res.stdout)
            if isinstance(obj, dict):
                parsed = obj
        except json.JSONDecodeError:
            parsed = None
    return res.returncode, parsed, res.stdout, res.stderr


def cmd_discover(args: argparse.Namespace) -> int:
    cfg = resolve_config_path(args.config)
    try:
        info = discover_env(cfg, harness=args.harness)
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(info, indent=2))
    return 0


def cmd_save_routing(args: argparse.Namespace) -> int:
    cfg = resolve_config_path(args.config)
    raw = sys.stdin.read() if args.json_input == "-" else args.json_input
    try:
        harness = detect_harness(args.harness, find_binary("hc"))
        data = json.loads(raw)
        saved_path = save_routing(data, cfg, harness=harness)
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


def cmd_launch(args: argparse.Namespace) -> int:
    cfg = resolve_config_path(args.config)
    try:
        hc_bin = find_binary("hc")
        harness = detect_harness(args.harness, hc_bin)
        target = _resolve_target(args, cfg, harness)
        prompt = _read_prompt(args)
        hc_cmd_bin = hc_bin or "hc"
        agent = target["agent"]
        on_machine = target["on"]
        read_only = target["read_only"]

        agent_bin = None if (args.dry_run or agent == "custom") else find_binary(agent)
        if not args.dry_run and not hc_bin:
            raise ValueError("hc binary not found")
        if not args.dry_run and agent != "custom" and not agent_bin:
            raise ValueError(f"agent binary {agent!r} not found")

        pass_inline = None if args.no_inline_prompt else prompt
        agent_argv, prompt_inline = build_agent_argv(
            agent=agent,
            model=target["model"],
            effort=target["effort"],
            agent_bin=agent_bin,
            prompt=pass_inline,
            read_only=read_only,
            custom_cmd=target["custom_cmd"],
        )
        labels = {
            "herdr-delegate.agent": agent,
            "herdr-delegate.role": target["role"],
            "herdr-delegate.harness": harness,
        }
        if read_only:
            labels["herdr-delegate.mode"] = "read-only"
        if target["tier"]:
            labels["herdr-delegate.tier"] = target["tier"]
        if target["model"]:
            labels["herdr-delegate.model"] = target["model"]
        if args.task_id:
            labels["herdr-delegate.task"] = args.task_id

        hc_cmd = build_hc_run_cmd(
            hc_bin=hc_cmd_bin,
            name=args.name,
            cwd=args.cwd,
            agent_argv=agent_argv,
            labels=labels,
            on_machine=on_machine,
            no_parent=args.no_parent,
        )
    except (ValueError, OSError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    reply_file = args.reply_file or str(
        Path(tempfile.gettempdir()) / "herdr-delegate" / f"{args.name}.md"
    )
    result: dict[str, Any] = {
        "terminal": f"{on_machine}/{args.name}" if on_machine else args.name,
        "harness": harness,
        "role": target["role"],
        "read_only": read_only,
        "agent": agent,
        "model": target["model"],
        "effort": target["effort"],
        "tier": target["tier"],
        "on": on_machine,
        "prompt_inline": prompt_inline,
        "reply_file": reply_file,
        "cmd": hc_cmd,
    }
    if args.dry_run:
        result["dry_run"] = True
        print(json.dumps(result, indent=2))
        return 0

    Path(reply_file).parent.mkdir(parents=True, exist_ok=True)
    code, run_json, stdout, stderr = _run_json_cmd(hc_cmd, timeout=60)
    if code != 0:
        print(
            json.dumps({"error": "hc run failed", "code": code, "stderr": stderr.strip(), "stdout": stdout.strip()}),
            file=sys.stderr,
        )
        return 1

    address = (run_json or {}).get("address") or result["terminal"]
    result["address"] = address
    if run_json:
        result["launch"] = run_json

    if prompt and not prompt_inline:
        w_code, _, _, w_err = _run_json_cmd(
            [hc_cmd_bin, "wait", "--json", "--timeout", str(args.wait_ready_timeout), address],
            timeout=args.wait_ready_timeout + 15,
        )
        if w_code != 0:
            _, _, scr_out, _ = _run_json_cmd([hc_cmd_bin, "read", "--lines", "40", address], timeout=10)
            print(
                json.dumps({"error": "worker readiness wait failed", "target": address, "stderr": w_err.strip(), "screen": scr_out}),
                file=sys.stderr,
            )
            return 1
        s_code, s_json, s_out, s_err = _run_json_cmd(
            [hc_cmd_bin, "send", "--json", address, prompt], timeout=75
        )
        if s_code != 0:
            _, _, scr_out, _ = _run_json_cmd([hc_cmd_bin, "read", "--lines", "40", address], timeout=10)
            print(
                json.dumps({"error": "hc send failed", "target": address, "stderr": s_err.strip(), "stdout": s_out.strip(), "screen": scr_out}),
                file=sys.stderr,
            )
            return 1
        result["send"] = s_json or {"sent": True}

    print(json.dumps(result, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser for herdr_delegate."""
    parser = argparse.ArgumentParser(description="Herdr cross-agent delegation helper")
    parser.add_argument("--config", help="Override routing.json path")
    parser.add_argument("--harness", help="Override caller harness profile name (agy|claude|opencode|codex|default)")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_disc = sub.add_parser("discover", help="Discover caller harness, installed agents, models, hc and preset")
    p_disc.set_defaults(func=cmd_discover)

    p_save = sub.add_parser("save-routing", help="Validate and save routing profile for the active harness")
    p_save.add_argument("json_input", help="JSON string or '-' for stdin")
    p_save.set_defaults(func=cmd_save_routing)

    p_parse = sub.add_parser("parse-plan", help="Parse Task Table and verify block from a plan")
    p_parse.add_argument("plan", help="Path to docs/tasks/plan-<slug>.md")
    p_parse.set_defaults(func=cmd_parse_plan)

    p_launch = sub.add_parser("launch", help="Launch an interactive worker or explorer terminal via hc")
    p_launch.add_argument("--name", required=True, help="Unique hc terminal name")
    p_launch.add_argument("--cwd", default=".", help="Working directory")
    p_launch.add_argument("--role", default="worker", choices=VALID_ROLES, help="Role: worker|explorer|planner")
    p_launch.add_argument("--tier", help="Tier to resolve from routing.json")
    p_launch.add_argument("--agent", help="Explicit agent (opencode|claude|agy|codex|custom)")
    p_launch.add_argument("--model", help="Explicit model")
    p_launch.add_argument("--effort", help="Explicit effort")
    p_launch.add_argument("--custom-cmd", help="JSON array command when --agent custom")
    p_launch.add_argument("--read-only", action="store_true", help="Launch agent in read-only/plan mode")
    p_launch.add_argument("--prompt", help="Initial prompt text")
    p_launch.add_argument("--prompt-file", help="Path to file containing initial prompt")
    p_launch.add_argument("--reply-file", help="Path for worker's structured reply")
    p_launch.add_argument("--task-id", help="Optional task ID label (e.g. T1)")
    p_launch.add_argument("--on", help="Remote hc machine name")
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
